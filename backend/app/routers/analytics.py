"""Portfolio Performance Analytics and IPO Listing Performance endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IPO
from app.paper_trading.analytics import (
    compute_portfolio_performance,
    get_listing_performance_list,
    upsert_listing_prices,
)

router = APIRouter(tags=["Analytics & Listing Performance"])


class ListingPriceUpdateRequest(BaseModel):
    issue_price: Optional[float] = Field(default=None, gt=0)
    listing_open_price: Optional[float] = Field(default=None, gt=0)
    first_day_close_price: Optional[float] = Field(default=None, gt=0)
    one_week_price: Optional[float] = Field(default=None, gt=0)
    one_month_price: Optional[float] = Field(default=None, gt=0)
    three_month_price: Optional[float] = Field(default=None, gt=0)
    source_name: str = Field(default="Manual Official Exchange Check", min_length=2, max_length=100)
    freshness_status: str = Field(default="manual", pattern="^(live|delayed|final|manual|demo)$")


@router.get("/api/paper/performance")
def get_paper_performance(db: Session = Depends(get_db)) -> dict:
    """Return complete simulated portfolio analytics (drawdown, win/loss, monthly, IPO-wise)."""
    return compute_portfolio_performance(db)


@router.get("/api/listing-performance")
def list_listing_performance(
    board_type: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> List[dict]:
    """List post-listing performance across tracked IPOs (1D, 1W, 1M, 3M)."""
    return get_listing_performance_list(db, board_type=board_type, limit=limit)


@router.put("/api/ipos/{ipo_id}/listing-prices")
def update_listing_prices(
    ipo_id: int,
    payload: ListingPriceUpdateRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Update post-listing milestone prices for an IPO and recompute listing gain %."""
    ipo = db.scalar(select(IPO).where(IPO.id == ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {ipo_id} not found")

    lp = upsert_listing_prices(
        db=db,
        ipo=ipo,
        issue_price=payload.issue_price,
        listing_open_price=payload.listing_open_price,
        first_day_close_price=payload.first_day_close_price,
        one_week_price=payload.one_week_price,
        one_month_price=payload.one_month_price,
        three_month_price=payload.three_month_price,
        source_name=payload.source_name,
        freshness_status=payload.freshness_status,
    )
    return {
        "ipo_id": lp.ipo_id,
        "issue_price": lp.issue_price,
        "listing_open_price": lp.listing_open_price,
        "listing_gain_pct": lp.listing_gain_pct,
        "first_day_close_price": lp.first_day_close_price,
        "one_week_price": lp.one_week_price,
        "one_month_price": lp.one_month_price,
        "three_month_price": lp.three_month_price,
        "source_name": lp.source_name,
        "freshness_status": lp.freshness_status,
        "retrieved_at": lp.retrieved_at.isoformat(),
    }
