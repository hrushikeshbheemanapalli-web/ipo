"""Stable identifier helpers to prevent duplicate IPO records across providers."""

import re
from datetime import date
from typing import Optional


def normalize_company_name(name: str) -> str:
    """Normalize company name by stripping legal suffixes and punctuation."""
    cleaned = name.strip().upper()
    cleaned = re.sub(r"[^A-Z0-9\s]", " ", cleaned)
    cleaned = re.sub(r"\b(LIMITED|LTD|PRIVATE|PVT|INDIA)\b", "", cleaned)
    cleaned = re.sub(r"\s+", "-", cleaned.strip())
    return cleaned.strip("-")


def build_stable_key(
    company_name: str,
    isin: Optional[str] = None,
    nse_symbol: Optional[str] = None,
    bse_symbol: Optional[str] = None,
    opening_date: Optional[date] = None,
) -> str:
    """
    Build a deterministic stable_key to deduplicate IPOs from multiple sources.
    Priority: ISIN -> NSE symbol + year -> BSE symbol + year -> normalized name + opening date.
    """
    if isin and isin.strip():
        return f"ISIN:{isin.strip().upper()}"
    year_suffix = str(opening_date.year) if opening_date else "NA"
    if nse_symbol and nse_symbol.strip():
        return f"NSE:{nse_symbol.strip().upper()}:{year_suffix}"
    if bse_symbol and bse_symbol.strip():
        return f"BSE:{bse_symbol.strip().upper()}:{year_suffix}"
    date_part = opening_date.isoformat() if opening_date else "NODATE"
    return f"NAME:{normalize_company_name(company_name)}:{date_part}"
