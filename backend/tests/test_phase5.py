"""Phase 5 automated tests: virtual capital, lot/category rules, 3-mode allotment, and P&L."""

from datetime import date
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
from app.services.seed_demo import seed_sample_test_ipos  # noqa: E402


@pytest.fixture()
def paper_client(tmp_path):
    db_file = tmp_path / "test_phase5.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_sample_test_ipos(db)
        open_ipo = IPO(
            stable_key="TEST:OPENIPO:2026",
            company_name="Open Infra Ltd",
            nse_symbol="OPENINFRA",
            board_type="MAINBOARD",
            opening_date=date(2026, 12, 15),
            closing_date=date(2026, 12, 18),
            price_band_min=190.0,
            price_band_max=200.0,
            lot_size=75,  # 1 lot = 15,000
            min_application_amount=15000.0,
            status="OPEN",
            is_demo=False,
            data_source="Test",
            source_freshness="manual",
        )
        small_ipo = IPO(
            stable_key="TEST:SMALLIPO:2026",
            company_name="Micro Cap Tech Ltd",
            nse_symbol="MICROTECH",
            board_type="MAINBOARD",
            opening_date=date(2026, 12, 15),
            closing_date=date(2026, 12, 18),
            price_band_min=45.0,
            price_band_max=50.0,
            lot_size=80,  # 1 lot = 4,000 (fits inside default ₹5,000)
            min_application_amount=4000.0,
            status="OPEN",
            is_demo=False,
            data_source="Test",
            source_freshness="manual",
        )
        db.add_all([open_ipo, small_ipo])
        db.commit()
        open_id = open_ipo.id
        small_id = small_ipo.id
        demo_listed_id = db.query(IPO).filter(IPO.is_demo.is_(True)).first().id

    app = create_app(enable_scheduler=False)

    def _override_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, open_id, small_id, demo_listed_id
    engine.dispose()


def test_virtual_capital_validation_and_lot_limits(paper_client):
    client, open_id, small_id, _ = paper_client

    # Default portfolio starts at ₹5,000
    port = client.get("/api/paper/portfolio").json()
    assert port["initial_virtual_capital"] == 5000.0
    assert port["available_capital"] == 5000.0

    # Applying for ₹15,000 lot with ₹5,000 capital fails cleanly
    insufficient = client.post(
        "/api/paper/applications",
        json={"ipo_id": open_id, "category": "RETAIL", "lots_applied": 1, "simulation_mode": "MANUAL"},
    )
    assert insufficient.status_code == 422
    assert "Insufficient virtual capital" in insufficient.json()["detail"]

    # Out-of-band bid price rejected
    bad_price = client.post(
        "/api/paper/applications",
        json={"ipo_id": small_id, "category": "RETAIL", "lots_applied": 1, "bid_price": 60.0},
    )
    assert bad_price.status_code == 422

    # User enters ₹3,00,000 virtual capital via text box initialization
    init_res = client.post(
        "/api/paper/portfolio/initialize",
        json={"virtual_capital": 300000.0, "reset_portfolio": False},
    )
    assert init_res.status_code == 200
    assert init_res.json()["available_capital"] == 300000.0

    # Retail order > ₹2,00,000 (14 lots * 15,000 = 2,10,000) rejected
    over_retail = client.post(
        "/api/paper/applications",
        json={"ipo_id": open_id, "category": "RETAIL", "lots_applied": 14},
    )
    assert over_retail.status_code == 422
    assert "RETAIL limit" in over_retail.json()["detail"]

    # sNII order <= ₹2,00,000 rejected
    under_snii = client.post(
        "/api/paper/applications",
        json={"ipo_id": open_id, "category": "sNII", "lots_applied": 2},
    )
    assert under_snii.status_code == 422


def test_all_three_allotment_modes_and_exit_pnl(paper_client):
    client, open_id, _, demo_listed_id = paper_client

    client.post("/api/paper/portfolio/initialize", json={"virtual_capital": 100000.0, "reset_portfolio": True})

    # 1. MANUAL mode: 2 lots (₹30,000 blocked) -> PARTIAL (1 lot allotted, ₹15,000 refunded)
    app1 = client.post(
        "/api/paper/applications",
        json={"ipo_id": open_id, "category": "RETAIL", "lots_applied": 2, "simulation_mode": "MANUAL"},
    )
    assert app1.status_code == 201
    app1_id = app1.json()["id"]
    assert app1.json()["status"] == "SUBMITTED"  # Never auto-allotted!
    assert app1.json()["amount_blocked"] == 30000.0

    allot1 = client.post(
        "/api/paper/allotments",
        json={"application_id": app1_id, "mode": "MANUAL", "manual_status": "PARTIAL", "allotted_lots": 1},
    )
    assert allot1.status_code == 200
    assert allot1.json()["allotted_shares"] == 75
    assert allot1.json()["allotted_amount"] == 15000.0
    assert allot1.json()["refund_amount"] == 15000.0

    port_mid = client.get("/api/paper/portfolio").json()
    assert port_mid["available_capital"] == 85000.0
    assert port_mid["allocated_capital"] == 15000.0

    # Exit at ₹250 -> listing gain +25%, gross profit = 75 * 50 = 3750, net < gross due to charges
    exit1 = client.post(f"/api/paper/applications/{app1_id}/exit", json={"exit_price": 250.0})
    assert exit1.status_code == 200
    ex = exit1.json()
    assert ex["listing_gain_pct"] == 25.0
    assert ex["gross_pnl"] == 3750.0
    assert ex["estimated_net_pnl"] < ex["gross_pnl"]
    assert "STT" in ex["cost_disclosure"]

    # 2. HISTORICAL_REPLAY on LISTED demo IPO
    app2 = client.post(
        "/api/paper/applications",
        json={"ipo_id": demo_listed_id, "category": "RETAIL", "lots_applied": 1, "simulation_mode": "HISTORICAL_REPLAY"},
    )
    assert app2.status_code == 201
    allot2 = client.post(
        "/api/paper/allotments",
        json={"application_id": app2.json()["id"], "mode": "HISTORICAL_REPLAY", "manual_status": "NOT_ALLOTTED"},
    )
    assert allot2.status_code == 200
    assert allot2.json()["allotment_status"] == "NOT_ALLOTTED"
    assert allot2.json()["refund_amount"] == app2.json()["amount_blocked"]

    # 3. HYPOTHETICAL_SIMULATION with explicit probability & disclosure
    app3 = client.post(
        "/api/paper/applications",
        json={"ipo_id": open_id, "category": "RETAIL", "lots_applied": 1, "simulation_mode": "HYPOTHETICAL_SIMULATION"},
    )
    assert app3.status_code == 201
    allot3 = client.post(
        "/api/paper/allotments",
        json={
            "application_id": app3.json()["id"],
            "mode": "HYPOTHETICAL_SIMULATION",
            "assumed_probability": 0.5,
            "rng_seed": 42,
        },
    )
    assert allot3.status_code == 200
    assert allot3.json()["assumed_probability"] == 0.5
    assert "HYPOTHETICAL SIMULATION ONLY" in allot3.json()["disclosure_note"]


def test_cancel_submitted_application_refunds_capital(paper_client):
    client, _, small_id, _ = paper_client
    app = client.post(
        "/api/paper/applications",
        json={"ipo_id": small_id, "category": "RETAIL", "lots_applied": 1},
    ).json()
    assert client.get("/api/paper/portfolio").json()["available_capital"] == 1000.0

    cancel = client.post(f"/api/paper/applications/{app['id']}/cancel")
    assert cancel.status_code == 200
    assert client.get("/api/paper/portfolio").json()["available_capital"] == 5000.0
