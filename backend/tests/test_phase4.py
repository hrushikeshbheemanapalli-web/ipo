"""Phase 4 automated tests: subscription timeline, deltas, unavailable honesty, and comparison."""

from datetime import datetime, timedelta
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
from app.utils.formatting import IST  # noqa: E402


@pytest.fixture()
def phase4_client(tmp_path):
    db_file = tmp_path / "test_phase4.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_sample_test_ipos(db)
        bare_ipo = IPO(
            stable_key="TEST:NOSUB:2026",
            company_name="No Subscription Data Ltd",
            nse_symbol="NOSUB",
            board_type="MAINBOARD",
            status="UPCOMING",
            is_demo=False,
            data_source="Manual",
            source_freshness="manual",
        )
        db.add(bare_ipo)
        db.commit()
        bare_id = bare_ipo.id
        first_demo_id = db.query(IPO).filter(IPO.is_demo.is_(True)).first().id

    app = create_app(enable_scheduler=False)

    def _override_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, bare_id, first_demo_id
    engine.dispose()


def test_unavailable_subscription_returns_honest_status(phase4_client):
    client, bare_id, _ = phase4_client
    res = client.get(f"/api/ipos/{bare_id}/subscription")
    assert res.status_code == 200
    body = res.json()
    assert body["snapshot_count"] == 0
    assert body["latest"]["freshness_status"] == "unavailable"
    assert body["latest"]["total_sub"] is None


def test_subscription_history_snapshots_and_deltas(phase4_client):
    client, bare_id, _ = phase4_client

    # Reject empty payload
    bad = client.post(
        f"/api/ipos/{bare_id}/subscription/snapshots",
        json={"freshness_status": "delayed", "source_name": "Test"},
    )
    assert bad.status_code == 422

    t1 = datetime(2026, 12, 15, 11, 0, tzinfo=IST)
    t2 = t1 + timedelta(hours=5)

    r1 = client.post(
        f"/api/ipos/{bare_id}/subscription/snapshots",
        json={
            "retail_sub": 1.25,
            "nii_sub": 0.80,
            "qib_sub": 0.50,
            "total_sub": 0.90,
            "freshness_status": "delayed",
            "source_name": "NSE Delayed Check",
            "snapshot_at": t1.isoformat(),
        },
    )
    assert r1.status_code == 200

    r2 = client.post(
        f"/api/ipos/{bare_id}/subscription/snapshots",
        json={
            "retail_sub": 3.50,
            "nii_sub": 4.20,
            "qib_sub": 6.10,
            "total_sub": 4.45,
            "freshness_status": "final",
            "source_name": "NSE Final EOD",
            "snapshot_at": t2.isoformat(),
        },
    )
    assert r2.status_code == 200

    hist = client.get(f"/api/ipos/{bare_id}/subscription").json()
    assert hist["snapshot_count"] == 2
    assert hist["latest"]["freshness_status"] == "final"
    assert hist["history"][0]["total_delta"] is None
    assert hist["history"][1]["retail_delta"] == 2.25
    assert hist["history"][1]["nii_delta"] == 3.40
    assert hist["history"][1]["qib_delta"] == 5.60
    assert hist["history"][1]["total_delta"] == 3.55


def test_subscription_comparison_filtering(phase4_client):
    client, _, _ = phase4_client
    sme = client.get("/api/subscriptions/comparison?board_type=SME")
    assert sme.status_code == 200
    rows = sme.json()
    assert len(rows) == 1
    assert rows[0]["board_type"] == "SME"
    assert rows[0]["is_demo"] is True
