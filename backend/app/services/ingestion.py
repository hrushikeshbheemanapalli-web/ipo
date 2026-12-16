"""IPO data normalization, deduplication, ingestion, provider sync, and CSV/JSON import."""

import csv
import io
import json
from datetime import date
from typing import Any, List, Optional

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import DataProviderLog, IPO, IPODocument, SubscriptionSnapshot
from app.providers.base import (
    NormalizedDocument,
    NormalizedIPO,
    NormalizedSubscription,
    ProviderFetchResult,
    compute_ipo_status_from_dates,
)
from app.providers.bse_provider import BSEProvider
from app.providers.ipos_markets_provider import IPOsMarketsProvider
from app.providers.nse_provider import NSEProvider
from app.providers.rahulgokhale_provider import RahulGokhaleProvider
from app.providers.sebi_provider import SEBIProvider
from app.utils.formatting import now_ist
from app.utils.identifiers import build_stable_key, normalize_company_name


class ManualIPORecord(BaseModel):
    """Schema validating each row of a manual CSV or JSON import."""

    company_name: str = Field(min_length=2, max_length=255)
    nse_symbol: Optional[str] = None
    bse_symbol: Optional[str] = None
    isin: Optional[str] = None
    exchange: str = "NSE & BSE"
    board_type: str = "MAINBOARD"
    industry: Optional[str] = None
    opening_date: Optional[date] = None
    closing_date: Optional[date] = None
    allotment_date: Optional[date] = None
    listing_date: Optional[date] = None
    price_band_min: Optional[float] = Field(default=None, ge=0)
    price_band_max: Optional[float] = Field(default=None, ge=0)
    issue_price: Optional[float] = Field(default=None, ge=0)
    lot_size: Optional[int] = Field(default=None, gt=0)
    issue_size_cr: Optional[float] = Field(default=None, ge=0)
    fresh_issue_cr: Optional[float] = Field(default=None, ge=0)
    ofs_amount_cr: Optional[float] = Field(default=None, ge=0)
    registrar: Optional[str] = None
    drhp_url: Optional[str] = None
    rhp_url: Optional[str] = None
    status: Optional[str] = None


def _find_matching_ipo(db: Session, norm: NormalizedIPO) -> Optional[IPO]:
    stable_key = build_stable_key(
        company_name=norm.company_name,
        isin=norm.isin,
        nse_symbol=norm.nse_symbol,
        bse_symbol=norm.bse_symbol,
        opening_date=norm.opening_date,
    )
    existing = db.scalar(select(IPO).where(IPO.stable_key == stable_key))
    if existing is not None:
        return existing

    if norm.isin:
        by_isin = db.scalar(select(IPO).where(IPO.isin == norm.isin.strip().upper()))
        if by_isin is not None:
            return by_isin

    if norm.nse_symbol:
        candidates = list(db.scalars(select(IPO).where(IPO.nse_symbol == norm.nse_symbol.strip().upper())))
        for cand in candidates:
            if cand.opening_date == norm.opening_date or norm.opening_date is None or cand.opening_date is None:
                return cand

    if norm.bse_symbol:
        candidates = list(db.scalars(select(IPO).where(IPO.bse_symbol == norm.bse_symbol.strip())))
        for cand in candidates:
            if cand.opening_date == norm.opening_date or norm.opening_date is None or cand.opening_date is None:
                return cand

    norm_target = normalize_company_name(norm.company_name)
    for cand in db.scalars(select(IPO)):
        if normalize_company_name(cand.company_name) == norm_target:
            if cand.opening_date == norm.opening_date or norm.opening_date is None or cand.opening_date is None:
                return cand
    return None


def upsert_normalized_ipo(db: Session, norm: NormalizedIPO) -> tuple[IPO, bool]:
    """
    Insert or merge a normalized IPO record without creating duplicates.
    Returns (ipo, created_flag).
    """
    existing = _find_matching_ipo(db, norm)
    if existing is None:
        stable_key = build_stable_key(
            company_name=norm.company_name,
            isin=norm.isin,
            nse_symbol=norm.nse_symbol,
            bse_symbol=norm.bse_symbol,
            opening_date=norm.opening_date,
        )
        ipo = IPO(
            stable_key=stable_key,
            company_name=norm.company_name,
            nse_symbol=norm.nse_symbol.upper() if norm.nse_symbol else None,
            bse_symbol=norm.bse_symbol,
            isin=norm.isin.upper() if norm.isin else None,
            exchange=norm.exchange,
            board_type=norm.board_type,
            industry=norm.industry,
            opening_date=norm.opening_date,
            closing_date=norm.closing_date,
            allotment_date=norm.allotment_date,
            listing_date=norm.listing_date,
            price_band_min=norm.price_band_min,
            price_band_max=norm.price_band_max,
            issue_price=norm.issue_price,
            lot_size=norm.lot_size,
            min_application_amount=norm.min_application_amount,
            issue_size_cr=norm.issue_size_cr,
            fresh_issue_cr=norm.fresh_issue_cr,
            ofs_amount_cr=norm.ofs_amount_cr,
            registrar=norm.registrar,
            drhp_url=norm.drhp_url,
            rhp_url=norm.rhp_url,
            status=norm.status,
            is_demo=False,
            data_source=norm.data_source,
            source_freshness=norm.source_freshness,
            retrieved_at=norm.retrieved_at,
        )
        db.add(ipo)
        db.flush()
        _attach_documents(db, ipo, norm.documents)
        return ipo, True

    # Update non-null fields and keep status fresh
    updatable_fields = [
        "nse_symbol",
        "bse_symbol",
        "isin",
        "industry",
        "opening_date",
        "closing_date",
        "allotment_date",
        "listing_date",
        "price_band_min",
        "price_band_max",
        "issue_price",
        "lot_size",
        "min_application_amount",
        "issue_size_cr",
        "fresh_issue_cr",
        "ofs_amount_cr",
        "registrar",
        "drhp_url",
        "rhp_url",
    ]
    for field_name in updatable_fields:
        incoming_val = getattr(norm, field_name)
        if incoming_val is not None:
            setattr(existing, field_name, incoming_val)

    existing.status = norm.status
    existing.data_source = norm.data_source
    existing.source_freshness = norm.source_freshness
    existing.retrieved_at = norm.retrieved_at
    if existing.is_demo and norm.data_source != "Demo Historical Sample (Not Live)":
        existing.is_demo = False

    _attach_documents(db, existing, norm.documents)
    return existing, False


def _attach_documents(db: Session, ipo: IPO, docs: List[NormalizedDocument]) -> None:
    if not docs:
        return
    existing_urls = {
        url for url in db.scalars(select(IPODocument.url).where(IPODocument.ipo_id == ipo.id)) if url
    }
    for doc in docs:
        if doc.url in existing_urls:
            continue
        db.add(
            IPODocument(
                ipo_id=ipo.id,
                doc_type=doc.doc_type,
                title=doc.title,
                url=doc.url,
                source_name=doc.source_name,
            )
        )
        existing_urls.add(doc.url)


def ingest_subscription_snapshot(db: Session, sub: NormalizedSubscription) -> bool:
    """Match IPO and append a historical subscription snapshot when values/timestamp change."""
    ipo: Optional[IPO] = None
    if sub.nse_symbol:
        ipo = db.scalar(select(IPO).where(IPO.nse_symbol == sub.nse_symbol.strip().upper()).limit(1))
    if ipo is None and sub.bse_symbol:
        ipo = db.scalar(select(IPO).where(IPO.bse_symbol == sub.bse_symbol.strip()).limit(1))
    if ipo is None and sub.company_name:
        target = normalize_company_name(sub.company_name)
        for cand in db.scalars(select(IPO)):
            if normalize_company_name(cand.company_name) == target:
                ipo = cand
                break
    if ipo is None:
        return False

    latest = db.scalar(
        select(SubscriptionSnapshot)
        .where(SubscriptionSnapshot.ipo_id == ipo.id)
        .order_by(desc(SubscriptionSnapshot.snapshot_at))
        .limit(1)
    )
    if latest is not None:
        same_vals = (
            latest.retail_sub == sub.retail_sub
            and latest.nii_sub == sub.nii_sub
            and latest.qib_sub == sub.qib_sub
            and latest.total_sub == sub.total_sub
            and latest.freshness_status == sub.freshness_status
        )
        if same_vals:
            return False

    db.add(
        SubscriptionSnapshot(
            ipo_id=ipo.id,
            retail_sub=sub.retail_sub,
            nii_sub=sub.nii_sub,
            qib_sub=sub.qib_sub,
            employee_sub=sub.employee_sub,
            total_sub=sub.total_sub,
            freshness_status=sub.freshness_status,
            source_name=sub.source_name,
            snapshot_at=sub.snapshot_at,
        )
    )
    return True


def _link_sebi_documents(db: Session, docs: List[NormalizedDocument]) -> int:
    """Attach SEBI public filing documents to matching tracked IPOs."""
    linked = 0
    all_ipos = list(db.scalars(select(IPO)))
    if not all_ipos or not docs:
        return 0
    norm_map = [(normalize_company_name(ipo.company_name), ipo) for ipo in all_ipos]

    for doc in docs:
        norm_title = normalize_company_name(doc.title)
        for norm_name, ipo in norm_map:
            if len(norm_name) >= 5 and norm_name in norm_title:
                _attach_documents(db, ipo, [doc])
                if doc.doc_type == "RHP" and not ipo.rhp_url:
                    ipo.rhp_url = doc.url
                elif doc.doc_type == "DRHP" and not ipo.drhp_url:
                    ipo.drhp_url = doc.url
                linked += 1
                break
    return linked


def _log_provider_run(db: Session, result: ProviderFetchResult, records_count: int) -> None:
    db.add(
        DataProviderLog(
            provider_name=result.provider_name,
            endpoint=result.endpoint,
            status=result.status,
            http_status=result.http_status,
            records_fetched=records_count,
            latency_ms=result.latency_ms,
            error_message=result.error_message,
            checked_at=now_ist(),
        )
    )


def refresh_all_providers(
    db: Session,
    force_refresh: bool = False,
    provider_filter: Optional[str] = None,
) -> dict[str, Any]:
    """
    Execute free data providers safely, log outcomes, and ingest normalized records.
    """
    providers = [
        RahulGokhaleProvider(),
        IPOsMarketsProvider(),
        SEBIProvider(),
        NSEProvider(),
        BSEProvider(),
    ]

    if provider_filter:
        providers = [p for p in providers if provider_filter.lower() in p.provider_name.lower()]

    summary_results = []
    total_ipos_upserted = 0
    total_subs_saved = 0
    total_docs_linked = 0

    for provider in providers:
        result = provider.fetch(force_refresh=force_refresh)
        ipos_count = 0
        subs_count = 0
        docs_count = 0

        for norm_ipo in result.ipos:
            upsert_normalized_ipo(db, norm_ipo)
            ipos_count += 1

        db.flush()

        for norm_sub in result.subscriptions:
            if ingest_subscription_snapshot(db, norm_sub):
                subs_count += 1

        if result.documents:
            docs_count = _link_sebi_documents(db, result.documents)

        records_fetched = max(len(result.ipos), len(result.subscriptions), len(result.documents))
        _log_provider_run(db, result, records_fetched)

        total_ipos_upserted += ipos_count
        total_subs_saved += subs_count
        total_docs_linked += docs_count

        summary_results.append(
            {
                "provider_name": result.provider_name,
                "status": result.status,
                "http_status": result.http_status,
                "from_cache": result.from_cache,
                "latency_ms": result.latency_ms,
                "records_fetched": records_fetched,
                "ipos_processed": ipos_count,
                "subscriptions_saved": subs_count,
                "documents_linked": docs_count,
                "error_message": result.error_message,
            }
        )

    db.commit()
    return {
        "synced_at_ist": now_ist().isoformat(),
        "total_ipos_processed": total_ipos_upserted,
        "total_subscriptions_saved": total_subs_saved,
        "total_documents_linked": total_docs_linked,
        "providers": summary_results,
    }


def _clean_empty(row: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for k, v in row.items():
        if k is None:
            continue
        key = str(k).strip()
        if isinstance(v, str):
            val = v.strip()
            cleaned[key] = val if val != "" else None
        else:
            cleaned[key] = v
    return cleaned


def import_manual_records(
    db: Session,
    raw_content: str,
    file_format: str,
) -> dict[str, Any]:
    """
    Parse and validate manual CSV or JSON IPO records when live APIs are unavailable.
    """
    fmt = file_format.strip().lower()
    raw_rows: List[dict[str, Any]] = []

    if fmt == "json":
        parsed = json.loads(raw_content)
        if isinstance(parsed, dict) and isinstance(parsed.get("ipos"), list):
            raw_rows = parsed["ipos"]
        elif isinstance(parsed, list):
            raw_rows = parsed
        else:
            raise ValueError("JSON import must be an array of IPO objects or {'ipos': [...]}.")
    elif fmt == "csv":
        reader = csv.DictReader(io.StringIO(raw_content))
        raw_rows = list(reader)
    else:
        raise ValueError("Unsupported import format. Use 'csv' or 'json'.")

    created = 0
    updated = 0
    errors: list[dict[str, Any]] = []
    now = now_ist()

    for idx, raw_row in enumerate(raw_rows, start=1):
        try:
            cleaned = _clean_empty(raw_row)
            record = ManualIPORecord.model_validate(cleaned)
            board_type = "SME" if "SME" in record.board_type.upper() else "MAINBOARD"
            ref_price = record.issue_price or record.price_band_max
            min_app = (
                round(record.lot_size * ref_price, 2)
                if record.lot_size is not None and ref_price is not None
                else None
            )
            status = compute_ipo_status_from_dates(
                opening_date=record.opening_date,
                closing_date=record.closing_date,
                listing_date=record.listing_date,
                fallback_status=record.status,
            )
            norm = NormalizedIPO(
                company_name=record.company_name,
                nse_symbol=record.nse_symbol,
                bse_symbol=record.bse_symbol,
                isin=record.isin,
                exchange=record.exchange,
                board_type=board_type,
                industry=record.industry,
                opening_date=record.opening_date,
                closing_date=record.closing_date,
                allotment_date=record.allotment_date,
                listing_date=record.listing_date,
                price_band_min=record.price_band_min,
                price_band_max=record.price_band_max,
                issue_price=record.issue_price,
                lot_size=record.lot_size,
                min_application_amount=min_app,
                issue_size_cr=record.issue_size_cr,
                fresh_issue_cr=record.fresh_issue_cr,
                ofs_amount_cr=record.ofs_amount_cr,
                registrar=record.registrar,
                drhp_url=record.drhp_url,
                rhp_url=record.rhp_url,
                status=status,
                data_source=f"Manual {fmt.upper()} Import",
                source_freshness="manual",
                retrieved_at=now,
            )
            _ipo, is_new = upsert_normalized_ipo(db, norm)
            if is_new:
                created += 1
            else:
                updated += 1
        except (ValidationError, ValueError) as exc:
            errors.append({"row": idx, "error": str(exc)})

    db.add(
        DataProviderLog(
            provider_name=f"Manual {fmt.upper()} Import",
            endpoint="local://manual-import",
            status="SUCCESS" if not errors else ("FAILED" if created + updated == 0 else "SUCCESS"),
            http_status=200,
            records_fetched=created + updated,
            latency_ms=0,
            error_message=f"{len(errors)} row(s) rejected" if errors else None,
            checked_at=now,
        )
    )
    db.commit()

    return {
        "format": fmt,
        "created_count": created,
        "updated_count": updated,
        "error_count": len(errors),
        "errors": errors,
    }
