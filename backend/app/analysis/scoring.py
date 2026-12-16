"""Explainable 0-100 IPO Research Scoring Engine with Confidence Indicator (Zero GMP)."""

import json
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.analysis.fundamentals import get_ipo_financial_metrics
from app.models import IPO, IPOAnalysisScore, SubscriptionSnapshot, UserSetting
from app.utils.formatting import now_ist

DISCLAIMER = (
    "Educational research indicator only — not an investment recommendation. "
    "Grey Market Premium (GMP) is intentionally excluded and never used."
)


def _score_band(value: float, high: float, mid: float, higher_is_better: bool = True) -> float:
    """Map an observed metric onto [0.2, 1.0] cleanly without extreme cliffs."""
    if higher_is_better:
        if value >= high:
            return 1.0
        if value >= mid:
            return 0.65
        if value > 0:
            return 0.35
        return 0.15
    else:
        if value <= high:
            return 1.0
        if value <= mid:
            return 0.65
        return 0.2


def compute_explainable_score(
    db: Session,
    ipo: IPO,
    weights: Optional[Dict[str, float]] = None,
    persist: bool = True,
) -> Dict[str, Any]:
    """
    Compute transparent 0-100 research score across 5 categories without fabricating missing values.
    Penalizes insufficient evidence via confidence_score (0-100%) and 'Insufficient data' status.
    """
    setting = db.scalar(select(UserSetting).limit(1))
    w = weights or {
        "financial_strength": setting.weight_financial_strength if setting else 30.0,
        "valuation": setting.weight_valuation if setting else 25.0,
        "growth": setting.weight_growth if setting else 20.0,
        "governance": setting.weight_governance if setting else 15.0,
        "market_demand": setting.weight_market_demand if setting else 10.0,
    }
    weight_sum = sum(w.values())
    if abs(weight_sum - 100.0) > 0.01:
        raise ValueError(f"Scoring weights must sum to 100.0 (got {weight_sum:.2f}).")

    metrics_list = get_ipo_financial_metrics(db, ipo)
    metrics: Dict[str, Dict[str, Any]] = {m["metric_key"]: m for m in metrics_list}

    latest_sub = db.scalar(
        select(SubscriptionSnapshot)
        .where(SubscriptionSnapshot.ipo_id == ipo.id)
        .order_by(desc(SubscriptionSnapshot.snapshot_at))
        .limit(1)
    )

    positives: List[str] = []
    negatives: List[str] = []
    missing: List[str] = []
    total_expected_indicators = 14
    available_indicators = 0

    def _num(key: str) -> Optional[float]:
        m = metrics.get(key)
        if not m or m["availability_status"] == "unavailable":
            return None
        return m["metric_value"]

    # 1. Financial Strength (default 30)
    fs_parts: List[float] = []
    roe = _num("roe_pct")
    if roe is not None:
        available_indicators += 1
        s = _score_band(roe, high=18.0, mid=12.0, higher_is_better=True)
        fs_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"ROE is {roe:.2f}%.")
    else:
        missing.append("Return on Equity (ROE)")

    roce = _num("roce_pct")
    if roce is not None:
        available_indicators += 1
        s = _score_band(roce, high=18.0, mid=12.0, higher_is_better=True)
        fs_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"ROCE is {roce:.2f}%.")
    else:
        missing.append("Return on Capital Employed (ROCE)")

    ebitda_m = _num("ebitda_margin_pct")
    if ebitda_m is not None:
        available_indicators += 1
        s = _score_band(ebitda_m, high=18.0, mid=10.0, higher_is_better=True)
        fs_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"EBITDA margin stands at {ebitda_m:.2f}%.")
    else:
        missing.append("EBITDA Margin")

    de = _num("debt_to_equity")
    if de is not None:
        available_indicators += 1
        s = _score_band(de, high=0.5, mid=1.2, higher_is_better=False)
        fs_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"Debt-to-Equity ratio is {de:.2f}x.")
    else:
        missing.append("Debt-to-Equity Ratio")

    ocf = _num("operating_cash_flow_cr")
    if ocf is not None:
        available_indicators += 1
        s = 1.0 if ocf > 0 else 0.15
        fs_parts.append(s)
        (positives if ocf > 0 else negatives).append(f"Operating Cash Flow is ₹{ocf:.2f} Cr.")
    else:
        missing.append("Operating Cash Flow (OCF)")

    fcf = _num("free_cash_flow_cr")
    if fcf is not None:
        available_indicators += 1
        s = 1.0 if fcf > 0 else 0.3
        fs_parts.append(s)
        (positives if fcf > 0 else negatives).append(f"Free Cash Flow is ₹{fcf:.2f} Cr.")
    else:
        missing.append("Free Cash Flow (FCF)")

    # 2. Valuation (default 25)
    val_parts: List[float] = []
    pe = _num("pe_ratio")
    if pe is not None:
        available_indicators += 1
        s = _score_band(pe, high=22.0, mid=40.0, higher_is_better=False)
        val_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"P/E multiple at offer price is {pe:.2f}x.")
    else:
        missing.append("Price-to-Earnings (P/E)")

    pb = _num("pb_ratio")
    if pb is not None:
        available_indicators += 1
        s = _score_band(pb, high=3.0, mid=6.0, higher_is_better=False)
        val_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"P/B multiple at offer price is {pb:.2f}x.")
    else:
        missing.append("Price-to-Book (P/B)")

    # 3. Growth (default 20)
    gr_parts: List[float] = []
    rev_g = _num("revenue_growth_pct")
    if rev_g is not None:
        available_indicators += 1
        s = _score_band(rev_g, high=20.0, mid=10.0, higher_is_better=True)
        gr_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"YoY Revenue growth is {rev_g:.2f}%.")
    else:
        missing.append("Revenue Growth (YoY)")

    pat_g = _num("profit_growth_pct")
    if pat_g is not None:
        available_indicators += 1
        s = _score_band(pat_g, high=25.0, mid=12.0, higher_is_better=True)
        gr_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"YoY Profit growth is {pat_g:.2f}%.")
    else:
        missing.append("Net Profit Growth (YoY)")

    # 4. Management & Governance (default 15)
    gov_parts: List[float] = []
    prom = _num("promoter_holding_pct")
    if prom is not None:
        available_indicators += 1
        s = _score_band(prom, high=55.0, mid=35.0, higher_is_better=True)
        gov_parts.append(s)
        (positives if s >= 0.65 else negatives).append(f"Promoter shareholding is {prom:.2f}%.")
    else:
        missing.append("Promoter Shareholding %")

    fresh = _num("fresh_issue_ratio")
    if fresh is not None:
        available_indicators += 1
        s = 1.0 if fresh >= 60.0 else (0.65 if fresh >= 25.0 else 0.3)
        gov_parts.append(s)
        (positives if fresh >= 25.0 else negatives).append(
            f"Fresh issue accounts for {fresh:.1f}% of total offer (remaining is OFS)."
        )
    else:
        missing.append("Fresh Issue vs OFS Share")

    lit = metrics.get("litigation_and_risks")
    if lit and lit["availability_status"] != "unavailable" and lit.get("text_value"):
        available_indicators += 1
        txt = lit["text_value"].lower()
        high_risk_flag = any(k in txt for k in ("high", "material criminal", "sebi order", "severe"))
        s = 0.25 if high_risk_flag else 0.75
        gov_parts.append(s)
        (negatives if high_risk_flag else positives).append(
            f"Litigation/Risk disclosure reviewed: {lit['text_value'][:100]}"
        )
    else:
        missing.append("Litigation & Disclosed Risks")

    # 5. Market Demand (default 10) — strictly subscription data, NEVER GMP
    md_parts: List[float] = []
    if latest_sub and latest_sub.total_sub is not None:
        available_indicators += 1
        sub_x = latest_sub.total_sub
        s = _score_band(sub_x, high=10.0, mid=2.0, higher_is_better=True)
        md_parts.append(s)
        (positives if s >= 0.65 else negatives).append(
            f"Total subscription is {sub_x:.2f}x ({latest_sub.freshness_status}, source: {latest_sub.source_name})."
        )
    else:
        missing.append("Category Subscription Multiplier")

    # Aggregate category scores
    def _cat_score(parts: List[float], max_weight: float) -> Optional[float]:
        if not parts:
            return None
        return round((sum(parts) / len(parts)) * max_weight, 2)

    cat_scores = {
        "financial_strength": _cat_score(fs_parts, w["financial_strength"]),
        "valuation": _cat_score(val_parts, w["valuation"]),
        "growth": _cat_score(gr_parts, w["growth"]),
        "governance": _cat_score(gov_parts, w["governance"]),
        "market_demand": _cat_score(md_parts, w["market_demand"]),
    }

    fundamental_cats_with_data = sum(
        1 for k in ("financial_strength", "valuation", "growth", "governance") if cat_scores[k] is not None
    )
    confidence_score = round((available_indicators / total_expected_indicators) * 100.0, 1)

    available_weight = sum(w[k] for k, v in cat_scores.items() if v is not None)
    earned_sum = sum(v for v in cat_scores.values() if v is not None)

    if confidence_score < 35.0 or fundamental_cats_with_data < 2 or available_weight <= 0:
        total_score: Optional[float] = None
        classification = "Insufficient data"
        explanation = (
            f"Only {available_indicators} of {total_expected_indicators} indicators are available "
            f"(confidence {confidence_score:.1f}%). Insufficient fundamental evidence to assign a reliable score; "
            f"missing metrics are never treated as zero."
        )
    else:
        # Scale proportionally to 0-100 across available categories, while keeping confidence explicit
        total_score = round((earned_sum / available_weight) * 100.0, 2)
        if total_score >= 70.0:
            classification = "Strong research profile"
        elif total_score >= 45.0:
            classification = "Moderate research profile"
        else:
            classification = "High-risk research profile"

        explanation = (
            f"Research score {total_score:.1f}/100 ({classification}) computed from "
            f"{available_indicators}/{total_expected_indicators} available indicators "
            f"(evidence confidence: {confidence_score:.1f}%). {DISCLAIMER}"
        )

    now = now_ist()
    if persist:
        record = IPOAnalysisScore(
            ipo_id=ipo.id,
            total_score=total_score,
            financial_strength_score=cat_scores["financial_strength"],
            valuation_score=cat_scores["valuation"],
            growth_score=cat_scores["growth"],
            governance_score=cat_scores["governance"],
            market_demand_score=cat_scores["market_demand"],
            confidence_score=confidence_score,
            classification=classification,
            weights_json=json.dumps(w),
            positive_factors_json=json.dumps(positives),
            negative_factors_json=json.dumps(negatives),
            missing_data_json=json.dumps(missing),
            explanation=explanation,
            is_demo=ipo.is_demo,
            computed_at=now,
        )
        db.add(record)
        db.commit()

    return {
        "ipo_id": ipo.id,
        "company_name": ipo.company_name,
        "is_demo": ipo.is_demo,
        "total_score": total_score,
        "confidence_score": confidence_score,
        "classification": classification,
        "weights": w,
        "category_scores": {
            "financial_strength": {"earned": cat_scores["financial_strength"], "max": w["financial_strength"]},
            "valuation": {"earned": cat_scores["valuation"], "max": w["valuation"]},
            "growth": {"earned": cat_scores["growth"], "max": w["growth"]},
            "governance": {"earned": cat_scores["governance"], "max": w["governance"]},
            "market_demand": {"earned": cat_scores["market_demand"], "max": w["market_demand"]},
        },
        "positive_factors": positives,
        "negative_factors": negatives,
        "missing_data": missing,
        "explanation": explanation,
        "disclaimer": DISCLAIMER,
        "computed_at": now.isoformat(),
    }
