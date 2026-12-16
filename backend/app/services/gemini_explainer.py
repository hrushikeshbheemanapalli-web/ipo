"""Optional Gemini AI Explanation Module with deterministic citation-backed fallback."""

from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.analysis.fundamentals import get_ipo_financial_metrics
from app.analysis.scoring import compute_explainable_score
from app.config import get_settings
from app.models import IPO, IPODocument, SubscriptionSnapshot

GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-2.5-flash:generateContent"
)


def _build_grounded_context(db: Session, ipo: IPO) -> Dict[str, Any]:
    metrics = get_ipo_financial_metrics(db, ipo)
    available = [m for m in metrics if m["availability_status"] != "unavailable"]
    missing = [m["metric_label"] for m in metrics if m["availability_status"] == "unavailable"]
    docs = list(
        db.scalars(select(IPODocument).where(IPODocument.ipo_id == ipo.id).order_by(desc(IPODocument.retrieved_at)))
    )
    sub = db.scalar(
        select(SubscriptionSnapshot)
        .where(SubscriptionSnapshot.ipo_id == ipo.id)
        .order_by(desc(SubscriptionSnapshot.snapshot_at))
        .limit(1)
    )
    score = compute_explainable_score(db, ipo, persist=False)

    return {
        "company_name": ipo.company_name,
        "board_type": ipo.board_type,
        "is_demo": ipo.is_demo,
        "data_source": ipo.data_source,
        "source_freshness": ipo.source_freshness,
        "price_band": [ipo.price_band_min, ipo.price_band_max],
        "issue_price": ipo.issue_price,
        "issue_size_cr": ipo.issue_size_cr,
        "fresh_issue_cr": ipo.fresh_issue_cr,
        "ofs_amount_cr": ipo.ofs_amount_cr,
        "available_metrics": available,
        "missing_metrics": missing,
        "documents": [{"doc_type": d.doc_type, "title": d.title, "source": d.source_name} for d in docs],
        "latest_subscription": (
            {
                "retail": sub.retail_sub,
                "nii": sub.nii_sub,
                "qib": sub.qib_sub,
                "total": sub.total_sub,
                "freshness": sub.freshness_status,
                "source": sub.source_name,
            }
            if sub
            else None
        ),
        "score": score,
    }


def _offline_deterministic_explanation(
    task: str,
    ctx: Dict[str, Any],
    compare_ctx: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Produce a grounded, citation-backed explanation when GEMINI_API_KEY is absent/unavailable."""
    facts: List[str] = []
    interpretations: List[str] = []
    citations: List[str] = [f"IPO Master Record ({ctx['data_source']}, freshness: {ctx['source_freshness']})"]

    for m in ctx["available_metrics"]:
        if m["is_text"]:
            facts.append(f"{m['metric_label']}: {m['text_value']} (Source: {m['source_document']})")
        elif m["metric_value"] is not None:
            facts.append(
                f"{m['metric_label']}: {m['metric_value']}{m['unit'] or ''} "
                f"[{m['financial_year']}] (Source: {m['source_document']})"
            )
            citations.append(f"{m['metric_label']} -> {m['source_document']}")

    if task == "explain_ratios":
        if not ctx["available_metrics"]:
            interpretations.append("No financial ratios are currently populated for this IPO; ratios cannot be interpreted.")
        else:
            interpretations.append(
                "Financial ratios shown above are computed strictly from available statement records without substituting zeros for missing values."
            )
    elif task == "summarize_documents":
        if ctx["documents"]:
            for d in ctx["documents"]:
                facts.append(f"Document {d['doc_type']}: {d['title']} ({d['source']})")
                citations.append(f"{d['doc_type']}: {d['title']}")
        else:
            facts.append("No DRHP/RHP document records are attached to this IPO yet.")
        interpretations.append("Document summary reflects attached SEBI/provider filings only.")
    elif task == "explain_risks":
        risk_row = next((m for m in ctx["available_metrics"] if m["metric_key"] == "litigation_and_risks"), None)
        if risk_row:
            facts.append(f"Disclosed Litigation/Risk: {risk_row['text_value']}")
            interpretations.append("Review full Risk Factors section in the SEBI DRHP/RHP before any research conclusion.")
        else:
            interpretations.append("Litigation and risk disclosures are currently missing from the database.")
    elif task == "compare_valuations" and compare_ctx is not None:
        facts.append(
            f"Primary: {ctx['company_name']} — Issue/Band Price: {ctx['issue_price'] or ctx['price_band']}, "
            f"Score: {ctx['score']['total_score']} ({ctx['score']['classification']})."
        )
        facts.append(
            f"Comparison: {compare_ctx['company_name']} — Issue/Band Price: {compare_ctx['issue_price'] or compare_ctx['price_band']}, "
            f"Score: {compare_ctx['score']['total_score']} ({compare_ctx['score']['classification']})."
        )
        interpretations.append("Valuation comparison depends on verified EPS and Book Value; missing multiples are excluded.")
    else:  # explain_score
        sc = ctx["score"]
        facts.append(
            f"Score: {sc['total_score']} / 100 | Classification: {sc['classification']} | Confidence: {sc['confidence_score']}%"
        )
        interpretations.extend(sc["positive_factors"])
        interpretations.extend(sc["negative_factors"])

    return {
        "mode": "deterministic_offline",
        "gemini_used": False,
        "task": task,
        "company_name": ctx["company_name"],
        "source_facts": facts,
        "interpretations": interpretations,
        "citations": sorted(set(citations)),
        "missing_information": ctx["missing_metrics"],
        "note": "Generated locally from stored SQLite records (GEMINI_API_KEY not required). No figures were invented.",
    }


def generate_ai_explanation(
    db: Session,
    ipo: IPO,
    task: str,
    compare_ipo: Optional[IPO] = None,
    http_client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """
    Use optional Gemini API when GEMINI_API_KEY is configured, strictly grounded in stored records.
    Falls back cleanly to deterministic offline explanation if key is missing or API fails.
    """
    ctx = _build_grounded_context(db, ipo)
    compare_ctx = _build_grounded_context(db, compare_ipo) if compare_ipo is not None else None
    offline = _offline_deterministic_explanation(task, ctx, compare_ctx)

    api_key = get_settings().gemini_api_key.strip()
    if not api_key:
        return offline

    prompt = (
        "You are a financial research assistant for an Indian IPO educational tool.\n"
        "STRICT RULES:\n"
        "1. NEVER invent or estimate missing financial figures.\n"
        "2. Clearly separate SOURCE FACTS from INTERPRETATIONS.\n"
        "3. Cite the exact source_document or data_source for every figure.\n"
        "4. Explicitly list all MISSING INFORMATION.\n"
        f"TASK: {task}\n"
        f"PRIMARY RECORD: {ctx}\n"
        + (f"COMPARISON RECORD: {compare_ctx}\n" if compare_ctx else "")
    )

    try:
        body = {"contents": [{"parts": [{"text": prompt}]}]}
        url = f"{GEMINI_ENDPOINT}?key={api_key}"
        if http_client is not None:
            resp = http_client.post(url, json=body, timeout=15.0)
        else:
            with httpx.Client(timeout=15.0) as client:
                resp = client.post(url, json=body)

        if resp.status_code == 200:
            data = resp.json()
            text = (
                data.get("candidates", [{}])[0]
                .get("content", {})
                .get("parts", [{}])[0]
                .get("text", "")
            )
            if text:
                return {
                    **offline,
                    "mode": "gemini_api",
                    "gemini_used": True,
                    "ai_narrative": text,
                    "note": "Generated by Gemini using strictly grounded SQLite records.",
                }
    except Exception:
        pass

    return {
        **offline,
        "note": "Gemini API unavailable or errored; returned grounded offline explanation without fabricating figures.",
    }
