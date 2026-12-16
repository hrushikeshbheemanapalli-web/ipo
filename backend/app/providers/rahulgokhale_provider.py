"""Provider for rahulgokhale.in free IPO calendar JSON API."""

from datetime import date, datetime
from typing import Any, Optional

from app.providers.base import (
    BaseProvider,
    NormalizedDocument,
    NormalizedIPO,
    ProviderFetchResult,
    compute_ipo_status_from_dates,
)
from app.utils.formatting import IST, now_ist


def _parse_iso_date(val: Optional[str]) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _extract_numeric_price(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, dict):
        num = val.get("max") if val.get("max") is not None else val.get("min")
        return float(num) if num is not None else None
    return None


def _parse_iso_datetime(val: Optional[str]) -> datetime:
    if not val:
        return now_ist()
    try:
        dt = datetime.fromisoformat(str(val).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=IST)
        return dt.astimezone(IST)
    except ValueError:
        return now_ist()


class RahulGokhaleProvider(BaseProvider):
    """
    Free IPO calendar API (https://rahulgokhale.in/api/v1/ipos/latest.json).
    Terms require caching & polling at most a few times a day with attribution.
    """

    provider_name = "Rahul Gokhale IPO API"
    endpoint = "https://rahulgokhale.in/api/v1/ipos/latest.json"
    cache_ttl_seconds = 21600  # 6 hours cache respecting daily update terms
    timeout_seconds = 15.0

    def fetch(self, force_refresh: bool = False) -> ProviderFetchResult:
        payload, status, http_status, latency_ms, from_cache, err = self._get_text_or_json(
            self.endpoint, expect_json=True, force_refresh=force_refresh
        )
        if payload is None or not isinstance(payload, dict):
            return ProviderFetchResult(
                provider_name=self.provider_name,
                endpoint=self.endpoint,
                status=status,
                http_status=http_status,
                latency_ms=latency_ms,
                from_cache=from_cache,
                error_message=err or "Invalid JSON payload from rahulgokhale.in",
            )

        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
        retrieved_at = _parse_iso_datetime(meta.get("updated_at"))
        freshness = "cached" if from_cache else "delayed"

        issues = payload.get("issues")
        if not isinstance(issues, list):
            return ProviderFetchResult(
                provider_name=self.provider_name,
                endpoint=self.endpoint,
                status="FAILED",
                http_status=http_status,
                latency_ms=latency_ms,
                from_cache=from_cache,
                error_message="Expected 'issues' list in rahulgokhale.in response.",
            )

        normalized_ipos: list[NormalizedIPO] = []
        for raw in issues:
            if not isinstance(raw, dict) or not raw.get("name"):
                continue

            board_raw = str(raw.get("board") or "Mainboard").strip().upper()
            board_type = "SME" if "SME" in board_raw else "MAINBOARD"

            exchanges_raw = raw.get("exchanges") if isinstance(raw.get("exchanges"), list) else []
            exchange_str = " & ".join(str(x).upper() for x in exchanges_raw if x) or "NSE & BSE"

            symbol_obj = raw.get("symbol") if isinstance(raw.get("symbol"), dict) else {}
            nse_sym = symbol_obj.get("nse") or None
            bse_sym = str(symbol_obj["bse"]) if symbol_obj.get("bse") is not None else None

            price_band = raw.get("price_band") if isinstance(raw.get("price_band"), dict) else {}
            pb_min = float(price_band["min"]) if price_band.get("min") is not None else None
            pb_max = float(price_band["max"]) if price_band.get("max") is not None else None
            issue_price = _extract_numeric_price(raw.get("issue_price"))

            lot_size = int(raw["lot_size"]) if raw.get("lot_size") is not None else None
            min_inv = float(raw["min_investment"]) if raw.get("min_investment") is not None else None
            if min_inv is None and lot_size is not None and (issue_price or pb_max):
                min_inv = round(lot_size * float(issue_price or pb_max), 2)

            dates_obj = raw.get("dates") if isinstance(raw.get("dates"), dict) else {}
            open_dt = _parse_iso_date(dates_obj.get("open"))
            close_dt = _parse_iso_date(dates_obj.get("close"))
            allot_dt = _parse_iso_date(dates_obj.get("allotment"))
            list_dt = _parse_iso_date(dates_obj.get("listing"))

            computed_status = compute_ipo_status_from_dates(
                opening_date=open_dt,
                closing_date=close_dt,
                listing_date=list_dt,
                fallback_status=raw.get("status"),
            )

            prospectus = raw.get("prospectus") if isinstance(raw.get("prospectus"), dict) else {}
            docs_raw = raw.get("documents") if isinstance(raw.get("documents"), list) else []
            docs: list[NormalizedDocument] = []
            for d in docs_raw:
                if isinstance(d, dict) and d.get("url"):
                    docs.append(
                        NormalizedDocument(
                            doc_type=str(d.get("kind") or "DOCUMENT").upper(),
                            title=str(d.get("title") or raw["name"]),
                            url=str(d["url"]),
                            source_name="SEBI via rahulgokhale.in",
                            filed_on=_parse_iso_date(d.get("filed_on")),
                        )
                    )

            # Estimate gross issue size in Cr ONLY if both shares_offered and price are present
            shares_offered = raw.get("shares_offered")
            ref_price = issue_price or pb_max
            issue_size_cr: Optional[float] = None
            if shares_offered is not None and ref_price is not None:
                issue_size_cr = round((float(shares_offered) * float(ref_price)) / 1e7, 2)

            normalized_ipos.append(
                NormalizedIPO(
                    company_name=str(raw["name"]).strip(),
                    nse_symbol=nse_sym,
                    bse_symbol=bse_sym,
                    isin=raw.get("isin") or None,
                    exchange=exchange_str,
                    board_type=board_type,
                    industry=raw.get("industry") or None,
                    opening_date=open_dt,
                    closing_date=close_dt,
                    allotment_date=allot_dt,
                    listing_date=list_dt,
                    price_band_min=pb_min,
                    price_band_max=pb_max,
                    issue_price=issue_price,
                    lot_size=lot_size,
                    min_application_amount=min_inv,
                    issue_size_cr=issue_size_cr,
                    fresh_issue_cr=None,
                    ofs_amount_cr=None,
                    registrar=None,
                    drhp_url=prospectus.get("drhp") or None,
                    rhp_url=prospectus.get("rhp") or None,
                    status=computed_status,
                    data_source="rahulgokhale.in",
                    source_freshness=freshness,
                    retrieved_at=retrieved_at,
                    documents=docs,
                )
            )

        return ProviderFetchResult(
            provider_name=self.provider_name,
            endpoint=self.endpoint,
            status=status,
            http_status=http_status,
            latency_ms=latency_ms,
            from_cache=from_cache,
            retrieved_at=retrieved_at,
            ipos=normalized_ipos,
        )
