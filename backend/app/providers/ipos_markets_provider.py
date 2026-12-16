"""Provider for ipos.markets free IPO subscription JSON API."""

from datetime import datetime
from typing import Any, Optional

from app.providers.base import (
    BaseProvider,
    NormalizedSubscription,
    ProviderFetchResult,
)
from app.utils.formatting import IST, now_ist


def _parse_as_of(val: Optional[str]) -> datetime:
    if not val:
        return now_ist()
    s = str(val).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=IST)
        return dt.astimezone(IST)
    except ValueError:
        pass
    for fmt in ("%b %d %Y %I:%M%p", "%d %b %Y %I:%M%p"):
        try:
            return datetime.strptime(s, fmt).replace(tzinfo=IST)
        except ValueError:
            continue
    return now_ist()


class IPOsMarketsProvider(BaseProvider):
    """
    Free IPO subscription API (https://ipos.markets/api/v1/subscription).
    Provides official NSE/BSE category-wise subscription snapshots.
    """

    provider_name = "IPOs.Markets Subscription API"
    endpoint = "https://ipos.markets/api/v1/subscription"
    base_url = "https://ipos.markets"
    cache_ttl_seconds = 900  # 15 minutes cache
    timeout_seconds = 15.0

    def fetch_detail(
        self, path: str, force_refresh: bool = False
    ) -> Optional[dict[str, Any]]:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        payload, _status, _http, _lat, _cached, _err = self._get_text_or_json(
            url, expect_json=True, force_refresh=force_refresh
        )
        return payload if isinstance(payload, dict) else None

    def fetch(
        self, force_refresh: bool = False, max_detail_fetches: int = 20
    ) -> ProviderFetchResult:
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
                error_message=err or "Invalid JSON payload from ipos.markets",
            )

        issues = payload.get("issues")
        if not isinstance(issues, list):
            return ProviderFetchResult(
                provider_name=self.provider_name,
                endpoint=self.endpoint,
                status="FAILED",
                http_status=http_status,
                latency_ms=latency_ms,
                from_cache=from_cache,
                error_message="Expected 'issues' list in ipos.markets response.",
            )

        # Prioritize equity IPOs (mainboard and sme), skipping debt issues
        equity_issues = [
            item
            for item in issues
            if isinstance(item, dict) and str(item.get("board") or "").lower() in ("mainboard", "sme")
        ]

        # Put 'open' issues first so detail fetches prioritize active IPOs
        equity_issues.sort(
            key=lambda x: (0 if str(x.get("status") or "").lower() == "open" else 1)
        )

        snapshots: list[NormalizedSubscription] = []
        detail_count = 0

        for item in equity_issues:
            board_raw = str(item.get("board") or "mainboard").lower()
            board_type = "SME" if board_raw == "sme" else "MAINBOARD"
            nse_sym = item.get("symbol") or None
            bse_sym = str(item["bse"]) if item.get("bse") is not None else None

            total_times = item.get("total_times")
            if total_times is None:
                total_times = item.get("lower_bound_times")

            retail_sub = None
            nii_sub = None
            qib_sub = None
            emp_sub = None
            is_final = str(item.get("status") or "").lower() == "closed"

            detail_path = item.get("path")
            if detail_path and detail_count < max_detail_fetches:
                detail = self.fetch_detail(str(detail_path), force_refresh=force_refresh)
                detail_count += 1
                if detail:
                    is_final = bool(detail.get("final", is_final))
                    cats = detail.get("categories") if isinstance(detail.get("categories"), dict) else {}
                    if isinstance(cats.get("RII"), dict):
                        retail_sub = cats["RII"].get("times")
                    if isinstance(cats.get("NII"), dict):
                        nii_sub = cats["NII"].get("times")
                    if isinstance(cats.get("QIB"), dict):
                        qib_sub = cats["QIB"].get("times")
                    if isinstance(cats.get("EMP"), dict):
                        emp_sub = cats["EMP"].get("times")
                    if detail.get("total_times") is not None:
                        total_times = detail.get("total_times")

            freshness = "final" if is_final else ("cached" if from_cache else "delayed")
            snapshots.append(
                NormalizedSubscription(
                    company_name=str(item.get("name") or "").strip(),
                    nse_symbol=nse_sym,
                    bse_symbol=bse_sym,
                    board_type=board_type,
                    retail_sub=float(retail_sub) if retail_sub is not None else None,
                    nii_sub=float(nii_sub) if nii_sub is not None else None,
                    qib_sub=float(qib_sub) if qib_sub is not None else None,
                    employee_sub=float(emp_sub) if emp_sub is not None else None,
                    total_sub=float(total_times) if total_times is not None else None,
                    freshness_status=freshness,
                    source_name="ipos.markets (NSE/BSE)",
                    snapshot_at=_parse_as_of(item.get("as_of")),
                    detail_path=str(detail_path) if detail_path else None,
                )
            )

        return ProviderFetchResult(
            provider_name=self.provider_name,
            endpoint=self.endpoint,
            status=status,
            http_status=http_status,
            latency_ms=latency_ms,
            from_cache=from_cache,
            retrieved_at=_parse_as_of(payload.get("generated")),
            subscriptions=snapshots,
        )
