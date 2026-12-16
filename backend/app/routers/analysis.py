"""Fundamental analysis, explainable scoring, and PDF extraction endpoints."""

import json
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.analysis.fundamentals import get_ipo_financial_metrics, upsert_ipo_financials
from app.analysis.pdf_extractor import extract_ipo_pdf_highlights
from app.analysis.scoring import DISCLAIMER, compute_explainable_score
from app.database import get_db
from app.models import IPO, IPOAnalysisScore, UserSetting

router = APIRouter(prefix="/api/ipos", tags=["Analysis"])


class MetricInputItem(BaseModel):
    metric_key: str
    metric_value: Optional[float] = None
    text_value: Optional[str] = None
    financial_year: Optional[str] = None
    source_document: Optional[str] = None


class RawFinancialInputs(BaseModel):
    revenue_current_cr: Optional[float] = None
    revenue_prev_cr: Optional[float] = None
    pat_current_cr: Optional[float] = None
    pat_prev_cr: Optional[float] = None
    ebitda_cr: Optional[float] = None
    ebit_cr: Optional[float] = None
    net_worth_cr: Optional[float] = None
    total_debt_cr: Optional[float] = None
    capital_employed_cr: Optional[float] = None
    operating_cash_flow_cr: Optional[float] = None
    capex_cr: Optional[float] = None
    eps: Optional[float] = None
    book_value_per_share: Optional[float] = None


class FinancialsUpdateRequest(BaseModel):
    default_fy: str = Field(default="FY25", max_length=24)
    default_source: str = Field(default="Manual RHP Entry", max_length=255)
    raw_inputs: Optional[RawFinancialInputs] = None
    metrics: List[MetricInputItem] = Field(default_factory=list)


class ScoringWeightsInput(BaseModel):
    financial_strength: float = Field(ge=0.0, le=100.0)
    valuation: float = Field(ge=0.0, le=100.0)
    growth: float = Field(ge=0.0, le=100.0)
    governance: float = Field(ge=0.0, le=100.0)
    market_demand: float = Field(ge=0.0, le=100.0)


class RecomputeAnalysisRequest(BaseModel):
    weights: Optional[ScoringWeightsInput] = None
    save_weights_as_default: bool = False


def _get_ipo_or_404(db: Session, ipo_id: int) -> IPO:
    ipo = db.scalar(select(IPO).where(IPO.id == ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {ipo_id} not found")
    return ipo


@router.get("/{ipo_id}/financials")
def get_ipo_financials(ipo_id: int, db: Session = Depends(get_db)) -> dict:
    """Return all 16 fundamental analysis metrics with formula, FY, source, and availability."""
    ipo = _get_ipo_or_404(db, ipo_id)
    metrics = get_ipo_financial_metrics(db, ipo)
    available_count = sum(1 for m in metrics if m["availability_status"] != "unavailable")
    return {
        "ipo_id": ipo.id,
        "company_name": ipo.company_name,
        "is_demo": ipo.is_demo,
        "issue_price": ipo.issue_price,
        "price_band_max": ipo.price_band_max,
        "available_count": available_count,
        "total_metrics": len(metrics),
        "metrics": metrics,
    }


@router.put("/{ipo_id}/financials")
def save_ipo_financials(
    ipo_id: int,
    payload: FinancialsUpdateRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Enter manual fundamental metrics and/or raw statement inputs to compute ratios and rescore."""
    ipo = _get_ipo_or_404(db, ipo_id)
    raw_dict: Optional[Dict[str, Optional[float]]] = (
        payload.raw_inputs.model_dump() if payload.raw_inputs else None
    )
    metrics_payload = [m.model_dump() for m in payload.metrics]
    updated_metrics = upsert_ipo_financials(
        db=db,
        ipo=ipo,
        direct_metrics=metrics_payload,
        raw_inputs=raw_dict,
        default_fy=payload.default_fy,
        default_source=payload.default_source,
    )
    score_res = compute_explainable_score(db=db, ipo=ipo, persist=True)
    return {
        "ipo_id": ipo.id,
        "metrics": updated_metrics,
        "analysis": score_res,
    }


@router.get("/{ipo_id}/analysis")
def get_ipo_analysis(ipo_id: int, db: Session = Depends(get_db)) -> dict:
    """Return latest explainable IPO research score (or compute from current records)."""
    ipo = _get_ipo_or_404(db, ipo_id)
    latest = db.scalar(
        select(IPOAnalysisScore)
        .where(IPOAnalysisScore.ipo_id == ipo.id)
        .order_by(desc(IPOAnalysisScore.computed_at), desc(IPOAnalysisScore.id))
        .limit(1)
    )
    if latest is None or not latest.weights_json:
        return compute_explainable_score(db=db, ipo=ipo, persist=True)

    weights = json.loads(latest.weights_json)
    return {
        "ipo_id": ipo.id,
        "company_name": ipo.company_name,
        "is_demo": ipo.is_demo,
        "total_score": latest.total_score,
        "confidence_score": latest.confidence_score,
        "classification": latest.classification,
        "weights": weights,
        "category_scores": {
            "financial_strength": {"earned": latest.financial_strength_score, "max": weights.get("financial_strength", 30.0)},
            "valuation": {"earned": latest.valuation_score, "max": weights.get("valuation", 25.0)},
            "growth": {"earned": latest.growth_score, "max": weights.get("growth", 20.0)},
            "governance": {"earned": latest.governance_score, "max": weights.get("governance", 15.0)},
            "market_demand": {"earned": latest.market_demand_score, "max": weights.get("market_demand", 10.0)},
        },
        "positive_factors": json.loads(latest.positive_factors_json or "[]"),
        "negative_factors": json.loads(latest.negative_factors_json or "[]"),
        "missing_data": json.loads(latest.missing_data_json or "[]"),
        "explanation": latest.explanation,
        "disclaimer": DISCLAIMER,
        "computed_at": latest.computed_at.isoformat(),
    }


@router.post("/{ipo_id}/analysis/recompute")
def recompute_ipo_analysis(
    ipo_id: int,
    payload: RecomputeAnalysisRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Recompute research score with current or custom category weights."""
    ipo = _get_ipo_or_404(db, ipo_id)
    weights_dict = payload.weights.model_dump() if payload.weights else None
    if weights_dict is not None:
        total_w = sum(weights_dict.values())
        if abs(total_w - 100.0) > 0.01:
            raise HTTPException(
                status_code=422,
                detail=f"Scoring weights must sum to 100.0 (got {total_w:.2f}).",
            )
        if payload.save_weights_as_default:
            setting = db.scalar(select(UserSetting).limit(1))
            if setting is not None:
                setting.weight_financial_strength = weights_dict["financial_strength"]
                setting.weight_valuation = weights_dict["valuation"]
                setting.weight_growth = weights_dict["growth"]
                setting.weight_governance = weights_dict["governance"]
                setting.weight_market_demand = weights_dict["market_demand"]
                db.flush()

    return compute_explainable_score(db=db, ipo=ipo, weights=weights_dict, persist=True)


@router.post("/{ipo_id}/documents/extract-pdf")
async def extract_ipo_pdf(
    ipo_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Scan an uploaded DRHP/RHP PDF locally via PyMuPDF and return verified text excerpts."""
    _get_ipo_or_404(db, ipo_id)
    filename = (file.filename or "").lower()
    if not filename.endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only .pdf files are supported.")
    pdf_bytes = await file.read()
    if len(pdf_bytes) > 50 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="PDF file exceeds 50 MB limit.")
    try:
        return extract_ipo_pdf_highlights(pdf_bytes)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Could not parse PDF: {exc}") from exc
