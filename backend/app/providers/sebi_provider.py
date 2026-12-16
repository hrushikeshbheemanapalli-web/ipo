"""Provider for SEBI public issues filings page (authoritative DRHP/RHP source)."""

from datetime import date, datetime
from typing import Optional

from bs4 import BeautifulSoup

from app.providers.base import BaseProvider, NormalizedDocument, ProviderFetchResult


def _parse_sebi_date(raw: str) -> Optional[date]:
    cleaned = raw.strip()
    for fmt in ("%b %d, %Y", "%B %d, %Y", "%d %b %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    return None


def _classify_sebi_doc(title: str) -> str:
    upper = title.upper()
    if "CORRIGENDUM" in upper or "ADDENDUM" in upper:
        return "ADDENDUM"
    if "UDRHP" in upper or "DRHP" in upper:
        return "DRHP"
    if "RHP" in upper:
        return "RHP"
    return "FILING"


class SEBIProvider(BaseProvider):
    """Permitted public-page parser for SEBI Public Issues filings table."""

    provider_name = "SEBI Offer Documents"
    endpoint = "https://www.sebi.gov.in/sebiweb/home/HomeAction.do?doListing=yes&sid=3&ssid=15&smid=10"
    cache_ttl_seconds = 21600  # 6 hours cache
    timeout_seconds = 15.0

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
                error_message=err or "Empty HTML response from SEBI",
            )

        soup = BeautifulSoup(html, "html.parser")
        docs: list[NormalizedDocument] = []
        for tr in soup.select("table tr"):
            tds = tr.find_all("td")
            if len(tds) < 2:
                continue
            filed_on = _parse_sebi_date(tds[0].get_text(strip=True))
            anchor = tds[1].find("a", href=True)
            if not anchor:
                continue
            title = anchor.get_text(" ", strip=True)
            href = str(anchor["href"]).strip()
            if href.startswith("/"):
                href = f"https://www.sebi.gov.in{href}"
            docs.append(
                NormalizedDocument(
                    doc_type=_classify_sebi_doc(title),
                    title=title,
                    url=href,
                    source_name="SEBI",
                    filed_on=filed_on,
                )
            )

        return ProviderFetchResult(
            provider_name=self.provider_name,
            endpoint=self.endpoint,
            status=status,
            http_status=http_status,
            latency_ms=latency_ms,
            from_cache=from_cache,
            documents=docs,
        )
