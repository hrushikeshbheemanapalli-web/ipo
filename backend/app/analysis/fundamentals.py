"""Fundamental analysis metric catalog, derived ratio calculators, and persistence helpers."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import IPO, IPOFinancial


@dataclass(frozen=True)
class MetricDefinition:
    key: str
    label: str
    unit: Optional[str]
    formula: str
    category: str  # financial_strength | valuation | growth | governance | risk
    is_text: bool = False


METRIC_CATALOG: List[MetricDefinition] = [
    MetricDefinition(
        key="revenue_growth_pct",
        label="Revenue Growth (YoY)",
        unit="%",
        formula="((Revenue_FY_Current - Revenue_FY_Prev) / |Revenue_FY_Prev|) × 100",
        category="growth",
    ),
    MetricDefinition(
        key="profit_growth_pct",
        label="Net Profit Growth (YoY)",
        unit="%",
        formula="((PAT_FY_Current - PAT_FY_Prev) / |PAT_FY_Prev|) × 100",
        category="growth",
    ),
    MetricDefinition(
        key="ebitda_margin_pct",
        label="EBITDA Margin",
        unit="%",
        formula="(EBITDA / Revenue from Operations) × 100",
        category="financial_strength",
    ),
    MetricDefinition(
        key="net_profit_margin_pct",
        label="Net Profit Margin",
        unit="%",
        formula="(Profit After Tax / Total Revenue) × 100",
        category="financial_strength",
    ),
    MetricDefinition(
        key="eps",
        label="Earnings Per Share (EPS)",
        unit="₹",
        formula="Profit After Tax / Weighted Avg Equity Shares",
        category="valuation",
    ),
    MetricDefinition(
        key="pe_ratio",
        label="Price-to-Earnings (P/E)",
        unit="x",
        formula="Issue Price (or Upper Price Band) / EPS",
        category="valuation",
    ),
    MetricDefinition(
        key="pb_ratio",
        label="Price-to-Book (P/B)",
        unit="x",
        formula="Issue Price (or Upper Price Band) / Book Value Per Share",
        category="valuation",
    ),
    MetricDefinition(
        key="debt_to_equity",
        label="Debt-to-Equity Ratio",
        unit="x",
        formula="Total Borrowings / Total Shareholders' Equity",
        category="financial_strength",
    ),
    MetricDefinition(
        key="roe_pct",
        label="Return on Equity (ROE)",
        unit="%",
        formula="(Profit After Tax / Average Shareholders' Equity) × 100",
        category="financial_strength",
    ),
    MetricDefinition(
        key="roce_pct",
        label="Return on Capital Employed (ROCE)",
        unit="%",
        formula="(EBIT / Capital Employed) × 100",
        category="financial_strength",
    ),
    MetricDefinition(
        key="operating_cash_flow_cr",
        label="Operating Cash Flow (OCF)",
        unit="₹ Cr",
        formula="Net Cash Generated from Operating Activities",
        category="financial_strength",
    ),
    MetricDefinition(
        key="free_cash_flow_cr",
        label="Free Cash Flow (FCF)",
        unit="₹ Cr",
        formula="Operating Cash Flow - Capital Expenditure",
        category="financial_strength",
    ),
    MetricDefinition(
        key="promoter_holding_pct",
        label="Promoter Shareholding (Post/Pre-Issue)",
        unit="%",
        formula="(Promoter Shares / Total Shares) × 100",
        category="governance",
    ),
    MetricDefinition(
        key="fresh_issue_ratio",
        label="Fresh Issue vs OFS Share",
        unit="%",
        formula="(Fresh Issue ₹ Cr / Total Issue Size ₹ Cr) × 100",
        category="governance",
    ),
    MetricDefinition(
        key="related_party_transactions",
        label="Related-Party Transactions",
        unit=None,
        formula="Disclosed RPT materiality & terms from RHP/DRHP",
        category="governance",
        is_text=True,
    ),
    MetricDefinition(
        key="litigation_and_risks",
        label="Litigation & Disclosed Risks",
        unit=None,
        formula="Disclosed material litigation & risk factors from RHP/DRHP",
        category="risk",
        is_text=True,
    ),
]

CATALOG_BY_KEY: Dict[str, MetricDefinition] = {m.key: m for m in METRIC_CATALOG}


def compute_derived_ratios(
    ipo: IPO,
    raw_inputs: Dict[str, Optional[float]],
) -> Dict[str, Optional[float]]:
    """
    Derive valuation and margin ratios ONLY when all required inputs are present and valid.
    Never treats missing (None) values as 0.
    """
    derived: Dict[str, Optional[float]] = {}
    ref_price = ipo.issue_price if ipo.issue_price is not None else ipo.price_band_max

    # Revenue Growth %
    rev_curr = raw_inputs.get("revenue_current_cr")
    rev_prev = raw_inputs.get("revenue_prev_cr")
    if rev_curr is not None and rev_prev is not None and abs(rev_prev) > 0:
        derived["revenue_growth_pct"] = round(((rev_curr - rev_prev) / abs(rev_prev)) * 100.0, 2)

    # Profit Growth %
    pat_curr = raw_inputs.get("pat_current_cr")
    pat_prev = raw_inputs.get("pat_prev_cr")
    if pat_curr is not None and pat_prev is not None and abs(pat_prev) > 0:
        derived["profit_growth_pct"] = round(((pat_curr - pat_prev) / abs(pat_prev)) * 100.0, 2)

    # EBITDA Margin %
    ebitda = raw_inputs.get("ebitda_cr")
    if ebitda is not None and rev_curr is not None and rev_curr > 0:
        derived["ebitda_margin_pct"] = round((ebitda / rev_curr) * 100.0, 2)

    # Net Profit Margin %
    if pat_curr is not None and rev_curr is not None and rev_curr > 0:
        derived["net_profit_margin_pct"] = round((pat_curr / rev_curr) * 100.0, 2)

    # P/E Ratio
    eps = raw_inputs.get("eps")
    if ref_price is not None and eps is not None and eps > 0:
        derived["pe_ratio"] = round(ref_price / eps, 2)

    # P/B Ratio
    bvps = raw_inputs.get("book_value_per_share")
    if ref_price is not None and bvps is not None and bvps > 0:
        derived["pb_ratio"] = round(ref_price / bvps, 2)

    # Debt-to-Equity
    total_debt = raw_inputs.get("total_debt_cr")
    net_worth = raw_inputs.get("net_worth_cr")
    if total_debt is not None and net_worth is not None and net_worth > 0:
        derived["debt_to_equity"] = round(total_debt / net_worth, 2)

    # ROE %
    if pat_curr is not None and net_worth is not None and net_worth > 0:
        derived["roe_pct"] = round((pat_curr / net_worth) * 100.0, 2)

    # ROCE %
    ebit = raw_inputs.get("ebit_cr")
    cap_emp = raw_inputs.get("capital_employed_cr")
    if ebit is not None and cap_emp is not None and cap_emp > 0:
        derived["roce_pct"] = round((ebit / cap_emp) * 100.0, 2)

    # Free Cash Flow
    ocf = raw_inputs.get("operating_cash_flow_cr")
    capex = raw_inputs.get("capex_cr")
    if ocf is not None and capex is not None:
        derived["free_cash_flow_cr"] = round(ocf - abs(capex), 2)

    # Fresh Issue Share %
    if ipo.fresh_issue_cr is not None and ipo.issue_size_cr is not None and ipo.issue_size_cr > 0:
        derived["fresh_issue_ratio"] = round((ipo.fresh_issue_cr / ipo.issue_size_cr) * 100.0, 2)

    return derived


def get_ipo_financial_metrics(db: Session, ipo: IPO) -> List[Dict[str, Any]]:
    """
    Return the full standardized 16-metric fundamental sheet for an IPO.
    Unavailable metrics are explicitly marked 'unavailable' with value None.
    """
    existing_rows = {
        row.metric_key: row
        for row in db.scalars(select(IPOFinancial).where(IPOFinancial.ipo_id == ipo.id))
    }

    # Dynamically derive fresh_issue_ratio from IPO offer structure if not yet stored
    auto_fresh_pct: Optional[float] = None
    if ipo.fresh_issue_cr is not None and ipo.issue_size_cr is not None and ipo.issue_size_cr > 0:
        auto_fresh_pct = round((ipo.fresh_issue_cr / ipo.issue_size_cr) * 100.0, 2)

    results: List[Dict[str, Any]] = []
    for defn in METRIC_CATALOG:
        row = existing_rows.get(defn.key)
        if row is not None:
            results.append(
                {
                    "metric_key": defn.key,
                    "metric_label": defn.label,
                    "metric_value": row.metric_value,
                    "text_value": row.text_value,
                    "unit": defn.unit,
                    "financial_year": row.financial_year or "Unavailable",
                    "source_document": row.source_document or "Unavailable",
                    "formula": row.formula or defn.formula,
                    "availability_status": row.availability_status,
                    "category": defn.category,
                    "is_text": defn.is_text,
                }
            )
        elif defn.key == "fresh_issue_ratio" and auto_fresh_pct is not None:
            results.append(
                {
                    "metric_key": defn.key,
                    "metric_label": defn.label,
                    "metric_value": auto_fresh_pct,
                    "text_value": None,
                    "unit": defn.unit,
                    "financial_year": "Offer Structure",
                    "source_document": ipo.data_source,
                    "formula": defn.formula,
                    "availability_status": "computed",
                    "category": defn.category,
                    "is_text": defn.is_text,
                }
            )
        else:
            results.append(
                {
                    "metric_key": defn.key,
                    "metric_label": defn.label,
                    "metric_value": None,
                    "text_value": None,
                    "unit": defn.unit,
                    "financial_year": "Unavailable",
                    "source_document": "Unavailable",
                    "formula": defn.formula,
                    "availability_status": "unavailable",
                    "category": defn.category,
                    "is_text": defn.is_text,
                }
            )
    return results


def upsert_ipo_financials(
    db: Session,
    ipo: IPO,
    direct_metrics: List[Dict[str, Any]],
    raw_inputs: Optional[Dict[str, Optional[float]]] = None,
    default_fy: str = "FY25",
    default_source: str = "Manual Entry",
) -> List[Dict[str, Any]]:
    """
    Save manually entered metrics plus any derived ratios from raw financial inputs.
    """
    existing_rows = {
        row.metric_key: row
        for row in db.scalars(select(IPOFinancial).where(IPOFinancial.ipo_id == ipo.id))
    }

    def _save_metric(
        key: str,
        val: Optional[float],
        text_val: Optional[str],
        fy: str,
        src: str,
        status: str,
    ) -> None:
        defn = CATALOG_BY_KEY.get(key)
        if defn is None:
            return
        row = existing_rows.get(key)
        if row is None:
            row = IPOFinancial(
                ipo_id=ipo.id,
                metric_key=key,
                metric_label=defn.label,
                unit=defn.unit,
                formula=defn.formula,
            )
            db.add(row)
            existing_rows[key] = row

        row.metric_value = val
        row.text_value = text_val
        row.financial_year = fy
        row.source_document = src
        row.availability_status = status

    # 1. Apply derived metrics from raw inputs if provided
    if raw_inputs:
        derived = compute_derived_ratios(ipo, raw_inputs)
        # Also carry through direct raw metrics that map 1:1 (eps, ocf)
        if raw_inputs.get("eps") is not None:
            derived.setdefault("eps", round(float(raw_inputs["eps"]), 2))
        if raw_inputs.get("operating_cash_flow_cr") is not None:
            derived.setdefault("operating_cash_flow_cr", round(float(raw_inputs["operating_cash_flow_cr"]), 2))
        for k, v in derived.items():
            if v is not None:
                _save_metric(k, v, None, default_fy, default_source, "computed")

    # 2. Apply explicit metric entries (overrides computed if explicitly provided)
    for item in direct_metrics:
        key = item["metric_key"]
        if key not in CATALOG_BY_KEY:
            continue
        defn = CATALOG_BY_KEY[key]
        fy = item.get("financial_year") or default_fy
        src = item.get("source_document") or default_source

        if defn.is_text:
            text_val = (item.get("text_value") or "").strip() or None
            status = "manual" if text_val is not None else "unavailable"
            _save_metric(key, None, text_val, fy, src, status)
        else:
            num_val = item.get("metric_value")
            status = "manual" if num_val is not None else "unavailable"
            _save_metric(key, float(num_val) if num_val is not None else None, None, fy, src, status)

    db.flush()
    return get_ipo_financial_metrics(db, ipo)
