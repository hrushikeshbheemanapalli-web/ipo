"""Polite BSE public issues page provider (never bypasses 403/CDN restrictions)."""

from bs4 import BeautifulSoup

from app.providers.base import BaseProvider, NormalizedIPO, ProviderFetchResult
from app.utils.formatting import now_ist


class BSEProvider(BaseProvider):
    """
    Permitted public-page parser for BSE Public Issues table.
    If BSE returns 403 Access Denied or CAPTCHA, logs BLOCKED gracefully without bypass.
    """

    provider_name = "BSE India Public Issues"
    endpoint = "https://www.bseindia.com/markets/PublicIssues/IPOIssues_new.aspx?id=1&Type=p"
    cache_ttl_seconds = 3600
    timeout_seconds = 8.0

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
        if "access denied" in title_text.lower() or "access denied" in html[:500].lower():
            return ProviderFetchResult(
                provider_name=self.provider_name,
                endpoint=self.endpoint,
                status="BLOCKED",
                http_status=403,
                latency_ms=latency_ms,
                from_cache=False,
                error_message="BSE returned Access Denied; skipped without bypass.",
            )

        # Parse permitted HTML table if 200 OK public table is served
        ipos: list[NormalizedIPO] = []
        now = now_ist()
        for tr in soup.select("table tr"):
            cols = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(cols) >= 4 and cols[0] and "security name" not in cols[0].lower():
                ipos.append(
                    NormalizedIPO(
                        company_name=cols[0],
                        exchange="BSE",
                        board_type="SME" if "sme" in " ".join(cols).lower() else "MAINBOARD",
                        status="UPCOMING",
                        data_source="BSE India",
                        source_freshness="cached" if from_cache else "delayed",
                        retrieved_at=now,
                    )
                )

        return ProviderFetchResult(
            provider_name=self.provider_name,
            endpoint=self.endpoint,
            status=status if ipos else "FAILED",
            http_status=http_status,
            latency_ms=latency_ms,
            from_cache=from_cache,
            retrieved_at=now,
            ipos=ipos,
            error_message=None if ipos else "BSE public HTML returned 0 parseable IPO rows; use CSV/JSON import or rahulgokhale.in mirror.",
        )
