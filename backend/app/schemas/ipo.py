"""Pydantic response and request schemas for IPO endpoints."""

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class SubscriptionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    retail_sub: Optional[float] = None
    nii_sub: Optional[float] = None
    qib_sub: Optional[float] = None
    total_sub: Optional[float] = None
    freshness_status: str = "unavailable"
    source_name: str = "Unavailable"
    snapshot_at: Optional[datetime] = None


class ListingSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    issue_price: Optional[float] = None
    listing_open_price: Optional[float] = None
    first_day_close_price: Optional[float] = None
    listing_gain_pct: Optional[float] = None
    freshness_status: str = "unavailable"
    source_name: str = "Unavailable"


class IPOListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    stable_key: str
    company_name: str
    nse_symbol: Optional[str] = None
    bse_symbol: Optional[str] = None
    isin: Optional[str] = None
    exchange: str
    board_type: str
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
    status: str
    is_demo: bool
    data_source: str
    source_freshness: str
    retrieved_at: datetime
    latest_subscription: Optional[SubscriptionSummary] = None
    listing_price: Optional[ListingSummary] = None


class IPODocumentItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doc_type: str
    title: str
    url: Optional[str] = None
    source_name: str
    retrieved_at: datetime


class IPODetailResponse(IPOListItem):
    financials_count: int = 0
    analysis_classification: str = "Insufficient data"
    analysis_score: Optional[float] = None
    analysis_confidence: float = 0.0
    documents: List[IPODocumentItem] = []


class IPOListResponse(BaseModel):
    total: int
    items: List[IPOListItem]
    contains_demo_data: bool
