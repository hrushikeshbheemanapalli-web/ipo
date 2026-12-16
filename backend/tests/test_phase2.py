"""Phase 2 automated tests: providers, normalization, caching, API failure handling, and CSV/JSON import."""

from datetime import date, timedelta
from pathlib import Path
import json
import sys

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import IPO, IPODocument, SubscriptionSnapshot  # noqa: E402
from app.providers.base import NormalizedSubscription, compute_ipo_status_from_dates  # noqa: E402
from app.providers.bse_provider import BSEProvider  # noqa: E402
from app.providers.cache import ResponseCache  # noqa: E402
from app.providers.ipos_markets_provider import IPOsMarketsProvider  # noqa: E402
from app.providers.nse_provider import NSEProvider  # noqa: E402
from app.providers.rahulgokhale_provider import RahulGokhaleProvider  # noqa: E402
from app.providers.sebi_provider import SEBIProvider  # noqa: E402
from app.services.ingestion import (  # noqa: E402
    import_manual_records,
    ingest_subscription_snapshot,
    upsert_normalized_ipo,
)
from app.services.seed_demo import seed_initial_data  # noqa: E402
from app.utils.formatting import now_ist  # noqa: E402


@pytest.fixture()
def db_session(tmp_path):
    db_file = tmp_path / "test_phase2.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    with TestingSession() as session:
        seed_initial_data(session)
        yield engine, session
    engine.dispose()


def test_rahulgokhale_normalization_and_missing_fields(tmp_path):
    today = now_ist().date()
    mock_payload = {
        "meta": {"updated_at": "2026-12-16T12:43+05:30"},
        "issues": [
            {
                "id": "mockipo",
                "name": "Mock Biotech Limited",
                "board": "Mainboard",
                "exchanges": ["NSE"],
                "symbol": {"nse": "MOCKBIO", "bse": None},
                "isin": None,
                "price_band": {"min": 100, "max": 110},
                "issue_price": {"min": 110, "max": 110, "text": "₹110", "currency": "INR"},
                "lot_size": 100,
                "min_investment": None,
                "shares_offered": 1000000,
                "dates": {
                    "open": (today - timedelta(days=1)).isoformat(),
                    "close": (today + timedelta(days=1)).isoformat(),
                    "allotment": (today + timedelta(days=3)).isoformat(),
                    "listing": (today + timedelta(days=5)).isoformat(),
                },
                "status": "upcoming",
                "industry": None,
                "prospectus": {"rhp": "https://www.sebi.gov.in/mock-rhp.html", "drhp": None},
                "documents": [
                    {
                        "kind": "RHP",
                        "title": "Mock Biotech RHP",
                        "filed_on": "2026-12-10",
                        "url": "https://www.sebi.gov.in/mock-rhp.html",
                    }
                ],
            }
        ],
    }

    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=mock_payload)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cache = ResponseCache(cache_dir=tmp_path / "cache")
    provider = RahulGokhaleProvider(cache=cache, http_client=client)

    res = provider.fetch()
    assert res.status == "SUCCESS"
    assert len(res.ipos) == 1
    ipo = res.ipos[0]
    assert ipo.company_name == "Mock Biotech Limited"
    assert ipo.status == "OPEN"  # Recomputed dynamically from open/close dates
    assert ipo.issue_price == 110.0
    assert ipo.min_application_amount == 11000.0
    assert ipo.industry is None  # Never fabricated when missing
    assert ipo.bse_symbol is None
    assert ipo.issue_size_cr == 11.0
    assert len(ipo.documents) == 1

    # Second call should hit cache without hitting HTTP
    cached_res = provider.fetch()
    assert cached_res.status == "CACHED"
    assert cached_res.from_cache is True


def test_ipos_markets_subscription_mapping(tmp_path):
    index_payload = {
        "generated": "2026-12-16T15:12:28Z",
        "issues": [
            {
                "symbol": "MOCKBIO",
                "bse": "544999",
                "name": "Mock Biotech Limited",
                "board": "mainboard",
                "status": "open",
                "as_of": "2026-12-16T12:17:31Z",
                "total_times": 3.45,
                "path": "/api/v1/subscription/MOCKBIO.json",
            },
            {
                "symbol": "DEBT01",
                "name": "Debt Bond Co",
                "board": "debt",
                "status": "open",
                "total_times": 1.2,
            },
        ],
    }
    detail_payload = {
        "symbol": "MOCKBIO",
        "final": False,
        "total_times": 3.45,
        "categories": {
            "QIB": {"times": 5.10},
            "NII": {"times": 2.20},
            "RII": {"times": 1.80},
            "EMP": {"times": 0.90},
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/MOCKBIO.json"):
            return httpx.Response(200, json=detail_payload)
        return httpx.Response(200, json=index_payload)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = IPOsMarketsProvider(cache=ResponseCache(tmp_path / "cache"), http_client=client)
    res = provider.fetch()
    assert res.status == "SUCCESS"
    assert len(res.subscriptions) == 1  # debt skipped
    sub = res.subscriptions[0]
    assert sub.retail_sub == 1.80
    assert sub.nii_sub == 2.20
    assert sub.qib_sub == 5.10
    assert sub.total_sub == 3.45
    assert sub.freshness_status == "delayed"


def test_sebi_html_parsing(tmp_path):
    html = """
    <html><body><table>
      <tr><th>Date</th><th>Title</th></tr>
      <tr><td>Dec 12, 2026</td><td><a href="https://www.sebi.gov.in/filings/mock-drhp.html">Mock Biotech Limited - DRHP</a></td></tr>
    </table></body></html>
    """
    client = httpx.Client(transport=httpx.MockTransport(lambda _r: httpx.Response(200, text=html)))
    provider = SEBIProvider(cache=ResponseCache(tmp_path / "cache"), http_client=client)
    res = provider.fetch()
    assert res.status == "SUCCESS"
    assert len(res.documents) == 1
    assert res.documents[0].doc_type == "DRHP"
    assert res.documents[0].filed_on == date(2026, 12, 12)


def test_provider_failure_and_block_handling(tmp_path):
    # BSE 403 Access Denied -> BLOCKED without bypass
    bse_client = httpx.Client(
        transport=httpx.MockTransport(lambda _r: httpx.Response(403, text="<h1>Access Denied</h1>"))
    )
    bse_res = BSEProvider(cache=ResponseCache(tmp_path / "c1"), http_client=bse_client).fetch()
    assert bse_res.status == "BLOCKED"
    assert bse_res.http_status == 403

    # NSE Timeout -> TIMEOUT gracefully
    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated read timeout", request=request)

    nse_client = httpx.Client(transport=httpx.MockTransport(timeout_handler))
    nse_res = NSEProvider(cache=ResponseCache(tmp_path / "c2"), http_client=nse_client).fetch()
    assert nse_res.status == "TIMEOUT"
    assert "timed out" in (nse_res.error_message or "").lower()


def test_deduplication_and_subscription_history(db_session):
    _, session = db_session
    from app.providers.base import NormalizedIPO

    norm = NormalizedIPO(
        company_name="Apex Solar Limited",
        nse_symbol="APEXSOLAR",
        board_type="MAINBOARD",
        opening_date=date(2026, 12, 20),
        closing_date=date(2026, 12, 23),
        status="UPCOMING",
        data_source="rahulgokhale.in",
        source_freshness="delayed",
    )
    ipo1, created1 = upsert_normalized_ipo(session, norm)
    ipo2, created2 = upsert_normalized_ipo(session, norm)
    session.flush()
    assert created1 is True
    assert created2 is False
    assert ipo1.id == ipo2.id

    # Subscription snapshot preserves changes and skips identical repeats
    s1 = NormalizedSubscription(
        company_name="Apex Solar Limited",
        nse_symbol="APEXSOLAR",
        retail_sub=1.1,
        nii_sub=0.5,
        qib_sub=0.2,
        total_sub=0.6,
        freshness_status="delayed",
        source_name="ipos.markets",
        snapshot_at=now_ist(),
    )
    assert ingest_subscription_snapshot(session, s1) is True
    session.flush()
    assert ingest_subscription_snapshot(session, s1) is False  # identical skipped

    s2 = NormalizedSubscription(
        company_name="Apex Solar Limited",
        nse_symbol="APEXSOLAR",
        retail_sub=2.4,
        nii_sub=1.8,
        qib_sub=3.0,
        total_sub=2.5,
        freshness_status="final",
        source_name="ipos.markets",
        snapshot_at=now_ist(),
    )
    assert ingest_subscription_snapshot(session, s2) is True
    session.commit()

    snaps = list(session.scalars(select(SubscriptionSnapshot).where(SubscriptionSnapshot.ipo_id == ipo1.id)))
    assert len(snaps) == 2


def test_manual_csv_and_json_import_api(tmp_path):
    db_file = tmp_path / "import_test.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_initial_data(db)

    app = create_app(enable_scheduler=False)

    def _override_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db

    csv_text = (
        "company_name,nse_symbol,board_type,price_band_min,price_band_max,lot_size,status\n"
        "Alpha Valves Ltd,ALPHAVALVE,SME,100,110,1200,UPCOMING\n"
        ",BADROW,MAINBOARD,10,20,100,UPCOMING\n"
    )
    json_text = json.dumps(
        [
            {
                "company_name": "Beta Logistics Ltd",
                "nse_symbol": "BETALOG",
                "board_type": "MAINBOARD",
                "price_band_min": 200,
                "price_band_max": 215,
                "lot_size": 65,
            }
        ]
    )

    with TestClient(app) as client:
        r_csv = client.post("/api/providers/import-text", json={"format": "csv", "content": csv_text})
        assert r_csv.status_code == 200
        assert r_csv.json()["created_count"] == 1
        assert r_csv.json()["error_count"] == 1

        r_json = client.post("/api/providers/import-text", json={"format": "json", "content": json_text})
        assert r_json.status_code == 200
        assert r_json.json()["created_count"] == 1

        logs = client.get("/api/providers/logs")
        assert logs.status_code == 200
        assert len(logs.json()) >= 2

    engine.dispose()


def test_status_recomputation_helper():
    today = date(2026, 12, 16)
    assert compute_ipo_status_from_dates(date(2026, 12, 20), date(2026, 12, 22), date(2026, 12, 26), today_ist=today) == "UPCOMING"
    assert compute_ipo_status_from_dates(date(2026, 12, 15), date(2026, 12, 17), date(2026, 12, 22), today_ist=today) == "OPEN"
    assert compute_ipo_status_from_dates(date(2026, 12, 10), date(2026, 12, 12), date(2026, 12, 18), today_ist=today) == "CLOSED_AWAITING_ALLOTMENT"
    assert compute_ipo_status_from_dates(date(2026, 12, 1), date(2026, 12, 3), date(2026, 12, 10), today_ist=today) == "LISTED"
