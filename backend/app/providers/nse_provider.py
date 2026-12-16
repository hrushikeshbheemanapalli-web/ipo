"""Polite NSE public IPO page provider (never bypasses anti-bot protections)."""

from bs4 import BeautifulSoup

from app.providers.base import BaseProvider, ProviderFetchResult


class NSEProvider(BaseProvider):
    """
    Checks NSE public IPO calendar page.
    Never spoofs browser cookies or bypasses anti-bot controls; logs TIMEOUT/BLOCKED gracefully.
    """

    provider_name = "NSE India IPO Calendar"
    endpoint = "https://www.nseindia.com/market-data/all-upcoming-issues-ipo"
    cache_ttl_seconds = 3600
    timeout_seconds = 6.0

    def fetch(self, force_refresh: bool = False) -> ProviderFetchResult:
        html, status, http_status, latency_ms, from_cache, err = self._get_text_or_json(
            self.endpoint, expect_json=False, force_refresh=force_refresh
        )
        if not html or not isinstance(html, str):
            return ProviderFetchResult(
                provider_name=self.provider_name,
                endpoint=self.endpoint,
                status=status,
                http_status=http_status,
                latency_ms=latency_ms,
                from_cache=from_cache,
                error_message=err,
            )

        soup = BeautifulSoup(html, "html.parser")
        title_text = soup.title.get_text(strip=True) if soup.title else ""
        if "access denied" in title_text.lower() or "captcha" in html.lower():
            return ProviderFetchResult(
                provider_name=self.provider_name,
                endpoint=self.endpoint,
                status="BLOCKED",
                http_status=http_status,
                latency_ms=latency_ms,
                from_cache=False,
                error_message="NSE page gated by anti-bot protection; skipped without bypass.",
            )

        return ProviderFetchResult(
            provider_name=self.provider_name,
            endpoint=self.endpoint,
            status="FAILED",
            http_status=http_status,
            latency_ms=latency_ms,
            from_cache=from_cache,
            error_message="NSE public page is client-rendered (0 static records); use CSV/JSON import or rahulgokhale.in mirror.",
        )
