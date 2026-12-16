"""Phase 6 automated tests: listing performance, portfolio drawdown analytics, Telegram, and Gemini."""

from pathlib import Path
import sys

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import get_settings  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import IPO, UserSetting  # noqa: E402
from app.services.gemini_explainer import generate_ai_explanation  # noqa: E402
from app.services.seed_demo import seed_sample_test_ipos  # noqa: E402
from app.services.telegram_notifier import send_telegram_alert  # noqa: E402


@pytest.fixture()
def phase6_env(tmp_path):
    db_file = tmp_path / "test_phase6.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_sample_test_ipos(db)
        demo_ids = [row.id for row in db.query(IPO).order_by(IPO.id).all()]

    app = create_app(enable_scheduler=False)

    def _override_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, TestingSession, demo_ids
    engine.dispose()


def test_listing_performance_milestones_and_portfolio_drawdown(phase6_env):
    client, _, demo_ids = phase6_env
    ipo1, ipo2 = demo_ids[0], demo_ids[1]

    # Update 1W / 1M / 3M milestone prices on first demo IPO
    upd = client.put(
        f"/api/ipos/{ipo1}/listing-prices",
        json={
            "issue_price": 500.0,
            "listing_open_price": 1200.0,
            "first_day_close_price": 1313.0,
            "one_week_price": 1250.0,
            "one_month_price": 1150.0,
            "three_month_price": 1100.0,
            "source_name": "NSE Historical",
            "freshness_status": "demo",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["listing_gain_pct"] == 140.0

    lp_list = client.get("/api/listing-performance").json()
    matched = next(r for r in lp_list if r["ipo_id"] == ipo1)
    assert matched["one_week_pct"] == 150.0
    assert matched["one_month_pct"] == 130.0
    assert matched["three_month_pct"] == 120.0

    # Simulate one winning trade followed by one losing trade to verify win/loss & drawdown
    client.post("/api/paper/portfolio/initialize", json={"virtual_capital": 50000.0, "reset_portfolio": True})

    a1 = client.post(
        "/api/paper/applications",
        json={"ipo_id": ipo1, "category": "RETAIL", "lots_applied": 1, "simulation_mode": "HISTORICAL_REPLAY"},
    ).json()
    client.post(
        "/api/paper/allotments",
        json={"application_id": a1["id"], "mode": "HISTORICAL_REPLAY", "manual_status": "ALLOTTED"},
    )
    client.post(f"/api/paper/applications/{a1['id']}/exit", json={"exit_price": 600.0})  # +100/sh gain

    a2 = client.post(
        "/api/paper/applications",
        json={"ipo_id": ipo2, "category": "RETAIL", "lots_applied": 1, "simulation_mode": "HISTORICAL_REPLAY"},
    ).json()
    client.post(
        "/api/paper/allotments",
        json={"application_id": a2["id"], "mode": "HISTORICAL_REPLAY", "manual_status": "ALLOTTED"},
    )
    client.post(f"/api/paper/applications/{a2['id']}/exit", json={"exit_price": 20.0})  # -12/sh loss

    perf = client.get("/api/paper/performance").json()
    assert perf["closed_trades_count"] == 2
    assert perf["win_count"] == 1
    assert perf["loss_count"] == 1
    assert perf["win_loss_ratio"] == 1.0
    assert perf["worst_hypothetical_loss"] < 0
    assert perf["max_drawdown_inr"] > 0
    assert perf["max_drawdown_pct"] > 0
    assert len(perf["ipo_wise_performance"]) == 2
    assert len(perf["monthly_performance"]) >= 1
    assert "does not represent actual money" in perf["simulation_disclaimer"].lower()


def test_optional_telegram_works_without_token_and_with_mock(phase6_env, monkeypatch):
    client, TestingSession, _ = phase6_env

    # Without token configured
    res = client.post("/api/notifications/telegram/test", json={"event_type": "new_ipo", "message": "Hello"})
    assert res.status_code == 200
    assert res.json()["configured"] is False
    assert res.json()["sent"] is False

    # With mocked token + enabled setting
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "dummy-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")
    get_settings.cache_clear()
    try:
        with TestingSession() as db:
            setting = db.query(UserSetting).first()
            setting.telegram_notifications_enabled = True
            db.commit()

            mock_http = httpx.Client(
                transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"ok": True}))
            )
            sent = send_telegram_alert(db, "new_ipo", "New IPO Listed", http_client=mock_http)
            assert sent["configured"] is True
            assert sent["sent"] is True
    finally:
        get_settings.cache_clear()


def test_optional_gemini_works_offline_and_with_mock(phase6_env, monkeypatch):
    client, TestingSession, demo_ids = phase6_env

    # Offline mode (no GEMINI_API_KEY)
    res = client.post(
        "/api/ai/explain",
        json={"ipo_id": demo_ids[0], "task": "compare_valuations", "compare_ipo_id": demo_ids[1]},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["mode"] == "deterministic_offline"
    assert body["gemini_used"] is False
    assert len(body["missing_information"]) > 0
    assert len(body["citations"]) > 0

    # Mocked Gemini API response when key is configured
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-gemini-key")
    get_settings.cache_clear()
    try:
        with TestingSession() as db:
            ipo = db.query(IPO).filter(IPO.id == demo_ids[0]).first()
            mock_http = httpx.Client(
                transport=httpx.MockTransport(
                    lambda _r: httpx.Response(
                        200,
                        json={
                            "candidates": [
                                {"content": {"parts": [{"text": "SOURCE FACTS: Demo IPO. MISSING: ROE, EPS."}]}}
                            ]
                        },
                    )
                )
            )
            ai_res = generate_ai_explanation(db, ipo=ipo, task="explain_score", http_client=mock_http)
            assert ai_res["mode"] == "gemini_api"
            assert ai_res["gemini_used"] is True
            assert "SOURCE FACTS" in ai_res["ai_narrative"]
    finally:
        get_settings.cache_clear()
