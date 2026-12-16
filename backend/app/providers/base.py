"""Shared data provider contracts, normalized DTOs, and safe HTTP client."""

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, List, Optional
import time

import httpx

from app.providers.cache import ResponseCache
from app.utils.formatting import now_ist

USER_AGENT = "IPO-Intelligence-Research/0.2 (Educational Paper-Trading App; Python httpx)"


@dataclass
class NormalizedDocument:
    doc_type: str
    title: str
    url: str
    source_name: str
    filed_on: Optional[date] = None


@dataclass
class NormalizedIPO:
    company_name: str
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
    price_band_min: Optional[float] = None
    price_band_max: Optional[float] = None
    issue_price: Optional[float] = None
    lot_size: Optional[int] = None
    min_application_amount: Optional[float] = None
    issue_size_cr: Optional[float] = None
    fresh_issue_cr: Optional[float] = None
    ofs_amount_cr: Optional[float] = None
    registrar: Optional[str] = None
    drhp_url: Optional[str] = None
    rhp_url: Optional[str] = None
    status: str = "UPCOMING"
    data_source: str = "Unknown"
    source_freshness: str = "delayed"
    retrieved_at: datetime = field(default_factory=now_ist)
    documents: List[NormalizedDocument] = field(default_factory=list)


@dataclass
class NormalizedSubscription:
    company_name: str
    nse_symbol: Optional[str] = None
    bse_symbol: Optional[str] = None
    board_type: str = "MAINBOARD"
    retail_sub: Optional[float] = None
    nii_sub: Optional[float] = None
    qib_sub: Optional[float] = None
    employee_sub: Optional[float] = None
    total_sub: Optional[float] = None
    freshness_status: str = "delayed"
    source_name: str = "Unknown"
    snapshot_at: datetime = field(default_factory=now_ist)
    detail_path: Optional[str] = None


@dataclass
class ProviderFetchResult:
    provider_name: str
    endpoint: str
    status: str  # SUCCESS | CACHED | TIMEOUT | BLOCKED | FAILED
    http_status: Optional[int] = None
    latency_ms: Optional[int] = None
    from_cache: bool = False
    retrieved_at: datetime = field(default_factory=now_ist)
    error_message: Optional[str] = None
    ipos: List[NormalizedIPO] = field(default_factory=list)
    subscriptions: List[NormalizedSubscription] = field(default_factory=list)
    documents: List[NormalizedDocument] = field(default_factory=list)


def compute_ipo_status_from_dates(
    opening_date: Optional[date],
    closing_date: Optional[date],
    listing_date: Optional[date],
    fallback_status: Optional[str] = None,
    today_ist: Optional[date] = None,
) -> str:
    """
    Recompute IPO lifecycle status against current Asia/Kolkata date.
    Rule: upcoming < open <= close < awaiting < listing <= listed.
    """
    today = today_ist or now_ist().date()

    if listing_date and today >= listing_date:
        return "LISTED"
    if closing_date and today > closing_date:
        return "CLOSED_AWAITING_ALLOTMENT"
    if opening_date and closing_date and opening_date <= today <= closing_date:
        return "OPEN"
    if opening_date and today < opening_date:
        return "UPCOMING"

    mapping = {
        "upcoming": "UPCOMING",
        "open": "OPEN",
        "awaiting": "CLOSED_AWAITING_ALLOTMENT",
        "closed": "CLOSED_AWAITING_ALLOTMENT",
        "listing": "LISTED",
        "listed": "LISTED",
    }
    if fallback_status:
        return mapping.get(fallback_status.strip().lower(), "UPCOMING")
    return "UPCOMING"


class BaseProvider:
    """Base HTTP/HTML/JSON provider with safe timeout, cache, and no anti-bot bypass."""

    provider_name: str = "BaseProvider"
    endpoint: str = ""
    cache_ttl_seconds: int = 3600
    timeout_seconds: float = 12.0

    def __init__(
        self,
        cache: Optional[ResponseCache] = None,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self.cache = cache or ResponseCache()
        self._external_client = http_client

    def _get_text_or_json(
        self,
        url: str,
        expect_json: bool = True,
        force_refresh: bool = False,
        cache_key: Optional[str] = None,
    ) -> tuple[Optional[Any], str, Optional[int], int, bool, Optional[str]]:
        """
        Fetch URL politely or return cached response.
        Returns: (data, status, http_status, latency_ms, from_cache, error_message)
        Never bypasses CAPTCHA, 403 blocks, or access restrictions.
        """
        key = cache_key or f"{self.provider_name}:{url}"
        if not force_refresh:
            cached = self.cache.get(key, ttl_seconds=self.cache_ttl_seconds)
            if cached is not None:
                return cached["payload"], "CACHED", 200, 0, True, None

        start = time.perf_counter()
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "application/json, text/html;q=0.9,*/*;q=0.8",
        }
        try:
            if self._external_client is not None:
                resp = self._external_client.get(
                    url, headers=headers, timeout=self.timeout_seconds, follow_redirects=True
                )
            else:
                with httpx.Client(timeout=self.timeout_seconds, follow_redirects=True) as client:
                    resp = client.get(url, headers=headers)

            latency_ms = int((time.perf_counter() - start) * 1000)
            if resp.status_code in (401, 403, 429):
                return (
                    None,
                    "BLOCKED",
                    resp.status_code,
                    latency_ms,
                    False,
                    f"Source returned HTTP {resp.status_code} (access restricted/rate-limited; no bypass attempted).",
                )
            if resp.status_code >= 400:
                return (
                    None,
                    "FAILED",
                    resp.status_code,
                    latency_ms,
                    False,
                    f"Source returned HTTP {resp.status_code}.",
                )

            payload: Any = resp.json() if expect_json else resp.text
            self.cache.set(key, payload, source_url=url)
            return payload, "SUCCESS", resp.status_code, latency_ms, False, None

        except httpx.TimeoutException as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return (
                None,
                "TIMEOUT",
                None,
                latency_ms,
                False,
                f"Request timed out after {self.timeout_seconds}s: {exc}",
            )
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return (
                None,
                "FAILED",
                None,
                latency_ms,
                False,
                f"{type(exc).__name__}: {exc}",
            )
