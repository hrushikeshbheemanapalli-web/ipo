"""Phase 7 automated tests: security/privacy guards, numerical accuracy, multipart upload, and E2E flow."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import IPO  # noqa: E402
from app.paper_trading.engine import calculate_sell_charges  # noqa: E402
from app.services.seed_demo import seed_sample_test_ipos  # noqa: E402


@pytest.fixture()
def phase7_client(tmp_path):
    db_file = tmp_path / "test_phase7.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_sample_test_ipos(db)
        demo_id = db.query(IPO).order_by(IPO.id).first().id

    app = create_app(enable_scheduler=False)

    def _override_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, demo_id
    engine.dispose()


def test_security_privacy_no_secrets_or_pii_exposed(phase7_client, monkeypatch):
    client, _ = phase7_client
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-gemini-xyz")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "super-secret-tg-token")

    health = client.get("/api/system/health").json()
    settings = client.get("/api/settings").json()

    serialized = f"{health} {settings}".lower()
    assert "super-secret-gemini-xyz" not in serialized
    assert "super-secret-tg-token" not in serialized
    for forbidden_key in ("pan", "upi_pin", "bank_account", "broker_password", "demat"):
        assert forbidden_key not in settings


def test_sell_charges_and_dashboard_portfolio_sync(phase7_client):
    client, demo_id = phase7_client

    # Exact sell charges verification on ₹10,000 sell value
    charges = calculate_sell_charges(10000.0)
    # 0.1% STT = 10.0, txn = 0.297, sebi = 0.01, dp = 15.93, gst = 0.05526 -> 26.29
    assert charges == 26.29

    # Initialize capital to ₹50,000 and complete full paper trade cycle
    client.post("/api/paper/portfolio/initialize", json={"virtual_capital": 50000.0, "reset_portfolio": True})
    app_res = client.post(
        "/api/paper/applications",
        json={"ipo_id": demo_id, "category": "RETAIL", "lots_applied": 1, "simulation_mode": "HISTORICAL_REPLAY"},
    )
    assert app_res.status_code == 201
    app_id = app_res.json()["id"]

    client.post(
        "/api/paper/allotments",
        json={"application_id": app_id, "mode": "HISTORICAL_REPLAY", "manual_status": "ALLOTTED"},
    )
    ex_res = client.post(f"/api/paper/applications/{app_id}/exit", json={"exit_price": 1000.0})
    assert ex_res.status_code == 200
    ex = ex_res.json()
    assert ex["listing_gain_pct"] == 100.0  # ((1000 - 500)/500)*100
    assert ex["gross_pnl"] == 15000.0  # 30 shares * (1000 - 500)
    assert ex["estimated_net_pnl"] == round(15000.0 - calculate_sell_charges(30000.0), 2)

    # Dashboard summary must accurately reflect the updated simulated portfolio value
    dash = client.get("/api/dashboard/summary").json()
    assert dash["portfolio"]["portfolio_value"] == ex["portfolio_value"]
    assert dash["portfolio"]["total_simulated_pnl"] == ex["estimated_net_pnl"]


def test_multipart_csv_file_upload_and_bad_extension_rejected(phase7_client):
    client, _ = phase7_client

    csv_bytes = (
        b"company_name,nse_symbol,board_type,price_band_min,price_band_max,lot_size,status\n"
        b"Gamma Precision Ltd,GAMMAPREC,MAINBOARD,95,100,150,UPCOMING\n"
    )
    ok = client.post(
        "/api/providers/import",
        files={"file": ("manual_ipos.csv", csv_bytes, "text/csv")},
    )
    assert ok.status_code == 200
    assert ok.json()["created_count"] == 1

    bad = client.post(
        "/api/providers/import",
        files={"file": ("bad.txt", b"hello", "text/plain")},
    )
    assert bad.status_code == 400
