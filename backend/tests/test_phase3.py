"""Phase 3 automated tests: 16 fundamental metrics, derived ratios, explainable scoring, missing data, and PyMuPDF."""

from pathlib import Path
import sys

import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.analysis.fundamentals import compute_derived_ratios, get_ipo_financial_metrics  # noqa: E402
from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import IPO  # noqa: E402
from app.services.seed_demo import seed_sample_test_ipos  # noqa: E402


@pytest.fixture()
def api_client_and_ipo(tmp_path):
    db_file = tmp_path / "test_phase3.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    with TestingSession() as db:
        seed_sample_test_ipos(db)
        first_ipo_id = db.query(IPO).first().id

    app = create_app(enable_scheduler=False)

    def _override_db():
        with TestingSession() as db:
            yield db

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as client:
        yield client, first_ipo_id
    engine.dispose()


def test_derived_ratios_never_treat_missing_as_zero():
    ipo = IPO(stable_key="TEST:1", company_name="Test Co", issue_price=200.0, issue_size_cr=500.0, fresh_issue_cr=400.0)
    derived = compute_derived_ratios(
        ipo,
        {
            "revenue_current_cr": 1200.0,
            "revenue_prev_cr": 1000.0,
            "pat_current_cr": 150.0,
            "pat_prev_cr": 100.0,
            "ebitda_cr": 240.0,
            "ebit_cr": 200.0,
            "net_worth_cr": 750.0,
            "total_debt_cr": 150.0,
            "capital_employed_cr": 900.0,
            "operating_cash_flow_cr": 180.0,
            "capex_cr": 40.0,
            "eps": 10.0,
            "book_value_per_share": 50.0,
        },
    )
    assert derived["revenue_growth_pct"] == 20.0
    assert derived["profit_growth_pct"] == 50.0
    assert derived["ebitda_margin_pct"] == 20.0
    assert derived["net_profit_margin_pct"] == 12.5
    assert derived["pe_ratio"] == 20.0
    assert derived["pb_ratio"] == 4.0
    assert derived["debt_to_equity"] == 0.2
    assert derived["roe_pct"] == 20.0
    assert derived["roce_pct"] == 22.22
    assert derived["free_cash_flow_cr"] == 140.0
    assert derived["fresh_issue_ratio"] == 80.0

    # Missing EPS or zero denominator must remain absent (not 0)
    sparse = compute_derived_ratios(ipo, {"revenue_current_cr": 100.0, "eps": None, "net_worth_cr": 0.0})
    assert "pe_ratio" not in sparse
    assert "roe_pct" not in sparse
    assert "ebitda_margin_pct" not in sparse


def test_missing_data_yields_insufficient_data_classification(api_client_and_ipo):
    client, ipo_id = api_client_and_ipo

    fin_res = client.get(f"/api/ipos/{ipo_id}/financials")
    assert fin_res.status_code == 200
    data = fin_res.json()
    assert data["total_metrics"] == 16
    unavailable = [m for m in data["metrics"] if m["availability_status"] == "unavailable"]
    assert len(unavailable) >= 14
    assert all(m["metric_value"] is None for m in unavailable)

    ana_res = client.get(f"/api/ipos/{ipo_id}/analysis")
    assert ana_res.status_code == 200
    score = ana_res.json()
    assert score["classification"] == "Insufficient data"
    assert score["total_score"] is None
    assert score["confidence_score"] < 35.0
    assert len(score["missing_data"]) > 0
    assert "GMP" in score["disclaimer"]


def test_strong_and_high_risk_scoring_profiles_and_weights(api_client_and_ipo):
    client, ipo_id = api_client_and_ipo

    # Enter strong fundamentals via raw inputs + promoter holding + low-risk litigation note
    put_strong = client.put(
        f"/api/ipos/{ipo_id}/financials",
        json={
            "default_fy": "FY25",
            "default_source": "Sample RHP",
            "raw_inputs": {
                "revenue_current_cr": 1500.0,
                "revenue_prev_cr": 1100.0,
                "pat_current_cr": 225.0,
                "pat_prev_cr": 140.0,
                "ebitda_cr": 330.0,
                "ebit_cr": 280.0,
                "net_worth_cr": 900.0,
                "total_debt_cr": 100.0,
                "capital_employed_cr": 1000.0,
                "operating_cash_flow_cr": 250.0,
                "capex_cr": 50.0,
                "eps": 28.0,
                "book_value_per_share": 180.0,
            },
            "metrics": [
                {"metric_key": "promoter_holding_pct", "metric_value": 64.5},
                {"metric_key": "litigation_and_risks", "text_value": "Routine tax matters only; no material criminal cases."},
            ],
        },
    )
    assert put_strong.status_code == 200
    strong_analysis = put_strong.json()["analysis"]
    assert strong_analysis["classification"] == "Strong research profile"
    assert strong_analysis["total_score"] >= 70.0
    assert strong_analysis["confidence_score"] >= 90.0
    assert len(strong_analysis["positive_factors"]) > 0

    # Weight validation: must sum to 100
    bad_wt = client.post(
        f"/api/ipos/{ipo_id}/analysis/recompute",
        json={
            "weights": {
                "financial_strength": 50,
                "valuation": 25,
                "growth": 20,
                "governance": 15,
                "market_demand": 10,
            }
        },
    )
    assert bad_wt.status_code == 422

    # Valid custom weight recompute
    good_wt = client.post(
        f"/api/ipos/{ipo_id}/analysis/recompute",
        json={
            "weights": {
                "financial_strength": 40,
                "valuation": 20,
                "growth": 20,
                "governance": 10,
                "market_demand": 10,
            },
            "save_weights_as_default": True,
        },
    )
    assert good_wt.status_code == 200
    assert good_wt.json()["weights"]["financial_strength"] == 40.0

    # Overwrite with high-risk profile
    put_risk = client.put(
        f"/api/ipos/{ipo_id}/financials",
        json={
            "default_fy": "FY25",
            "default_source": "Sample RHP",
            "raw_inputs": {
                "revenue_current_cr": 500.0,
                "revenue_prev_cr": 600.0,
                "pat_current_cr": -20.0,
                "pat_prev_cr": 10.0,
                "ebitda_cr": 15.0,
                "ebit_cr": 5.0,
                "net_worth_cr": 100.0,
                "total_debt_cr": 300.0,
                "capital_employed_cr": 400.0,
                "operating_cash_flow_cr": -40.0,
                "capex_cr": 20.0,
                "eps": 2.0,
                "book_value_per_share": 20.0,
            },
            "metrics": [
                {"metric_key": "promoter_holding_pct", "metric_value": 22.0},
                {"metric_key": "litigation_and_risks", "text_value": "High risk: material SEBI order and severe litigation pending."},
            ],
        },
    )
    assert put_risk.status_code == 200
    risk_analysis = put_risk.json()["analysis"]
    assert risk_analysis["classification"] == "High-risk research profile"
    assert risk_analysis["total_score"] < 45.0
    assert len(risk_analysis["negative_factors"]) > 0


def test_pymupdf_pdf_extraction(api_client_and_ipo):
    client, ipo_id = api_client_and_ipo

    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text(
        (72, 72),
        "SECTION II: RISK FACTORS\nInternal Risk Factors: Raw material price volatility.\n"
        "Restated Financial Summary: Revenue from operations grew over FY24.",
    )
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()

    res = client.post(
        f"/api/ipos/{ipo_id}/documents/extract-pdf",
        files={"file": ("sample_rhp.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_pages"] == 1
    assert len(body["sections"]["risk_factors"]) == 1
    assert len(body["sections"]["financial_summary"]) == 1
