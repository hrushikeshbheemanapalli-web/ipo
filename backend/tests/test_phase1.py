"""Phase 1 automated tests: database tables, deduplication, formatting, seed demo data, and API endpoints."""

from datetime import date, datetime
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import IPO  # noqa: E402
from app.services.seed_demo import seed_initial_data, seed_sample_test_ipos  # noqa: E402
from app.utils.formatting import IST, format_indian_date, format_indian_number, format_inr  # noqa: E402
from app.utils.identifiers import build_stable_key  # noqa: E402


@pytest.fixture()
def test_db_session(tmp_path):
    db_file = tmp_path / "test_phase1.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with TestingSession() as session:
        seed_sample_test_ipos(session)
        yield engine, session
    engine.dispose()


def test_all_12_tables_created(test_db_session):
    engine, _ = test_db_session
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "ipos",
        "ipo_financials",
        "ipo_documents",
        "subscription_snapshots",
        "ipo_analysis_scores",
        "paper_applications",
        "paper_allotments",
        "paper_portfolio",
        "listing_prices",
        "historical_performance",
        "data_provider_logs",
        "user_settings",
    }
    assert expected.issubset(tables)


def test_indian_formatting_and_ist():
    assert format_indian_number(148500.5, decimals=2) == "1,48,500.50"
    assert format_inr(5000, decimals=2) == "₹5,000.00"
    assert format_inr(-123456.78, decimals=2) == "-₹1,23,456.78"
    assert format_inr(None) == "Unavailable"
    dt = datetime(2024, 1, 16, 9, 15, tzinfo=IST)
    assert format_indian_date(dt) == "16 Jan 2024"


def test_duplicate_ipo_prevented_by_stable_key(test_db_session):
    _, session = test_db_session
    key = build_stable_key("Sample Corp Ltd", isin="INE999Z01010", opening_date=date(2024, 5, 1))
    session.add(IPO(stable_key=key, company_name="Sample Corp Ltd", isin="INE999Z01010"))
    session.commit()

    session.add(IPO(stable_key=key, company_name="Sample Corp Limited", isin="INE999Z01010"))
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


def test_seed_initial_data_purges_demo_ipos_and_keeps_original_only(tmp_path):
    db_file = tmp_path / "prod_clean.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as session:
        # Insert 1 demo IPO and 1 original IPO, then run production seed_initial_data
        session.add(IPO(stable_key="DEMO:1", company_name="Demo Co", is_demo=True, source_freshness="demo"))
        session.add(IPO(stable_key="ORIG:1", company_name="Original Co", is_demo=False, source_freshness="delayed"))
        session.commit()

        seed_initial_data(session)
        remaining = session.query(IPO).all()
        assert len(remaining) == 1
        assert remaining[0].company_name == "Original Co"
        assert remaining[0].is_demo is False
    engine.dispose()


def test_demo_seed_contains_at_least_five_labeled_ipos(test_db_session):
    _, session = test_db_session
    # Test helper seeds >= 5 clearly labeled sample IPOs in isolated test DB
    ipos = session.query(IPO).all()
    assert len(ipos) >= 5
    assert all(ipo.is_demo is True for ipo in ipos)
    assert all(ipo.source_freshness == "demo" for ipo in ipos)
    assert any(ipo.board_type == "MAINBOARD" for ipo in ipos)
    assert any(ipo.board_type == "SME" for ipo in ipos)


def test_phase1_api_endpoints(tmp_path):
    db_file = tmp_path / "api_test.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_sample_test_ipos(db)

    app = create_app()

    def _override_get_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_get_db

    with TestClient(app) as client:
        health = client.get("/api/system/health")
        assert health.status_code == 200
        h_json = health.json()
        assert h_json["paper_trading_only"] is True
        assert h_json["timezone"] == "Asia/Kolkata"
        assert h_json["database_connected"] is True

        summary = client.get("/api/dashboard/summary")
        assert summary.status_code == 200
        s_json = summary.json()
        assert s_json["total_ipos_tracked"] >= 5
        assert s_json["demo_records_count"] >= 5
        assert s_json["portfolio"]["portfolio_value"] == 5000.0

        ipos_res = client.get("/api/ipos?board_type=SME")
        assert ipos_res.status_code == 200
        assert ipos_res.json()["total"] == 1
        assert ipos_res.json()["items"][0]["is_demo"] is True

        detail_id = ipos_res.json()["items"][0]["id"]
        detail_res = client.get(f"/api/ipos/{detail_id}")
        assert detail_res.status_code == 200
        assert detail_res.json()["board_type"] == "SME"

        not_found = client.get("/api/ipos/999999")
        assert not_found.status_code == 404

        upd = client.patch("/api/settings", json={"virtual_capital": 10000.0, "theme": "light"})
        assert upd.status_code == 200
        assert upd.json()["virtual_capital"] == 10000.0
        assert upd.json()["theme"] == "light"

    engine.dispose()
