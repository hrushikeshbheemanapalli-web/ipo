"""IPO Tracker endpoints (search, status/exchange/board filters, sorting, and detail)."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import IPO, IPOAnalysisScore, IPODocument, IPOFinancial, SubscriptionSnapshot
from app.schemas.ipo import (
    IPODetailResponse,
    IPODocumentItem,
    IPOListItem,
    IPOListResponse,
    ListingSummary,
    SubscriptionSummary,
)

router = APIRouter(prefix="/api/ipos", tags=["IPOs"])


def _to_ipo_list_item(ipo: IPO, db: Session) -> IPOListItem:
    latest_sub = db.scalar(
        select(SubscriptionSnapshot)
        .where(SubscriptionSnapshot.ipo_id == ipo.id)
        .order_by(desc(SubscriptionSnapshot.snapshot_at))
        .limit(1)
    )
    return IPOListItem(
        id=ipo.id,
        stable_key=ipo.stable_key,
        company_name=ipo.company_name,
        nse_symbol=ipo.nse_symbol,
        bse_symbol=ipo.bse_symbol,
        isin=ipo.isin,
        exchange=ipo.exchange,
        board_type=ipo.board_type,
        industry=ipo.industry,
        opening_date=ipo.opening_date,
        closing_date=ipo.closing_date,
        allotment_date=ipo.allotment_date,
        listing_date=ipo.listing_date,
        price_band_min=ipo.price_band_min,
        price_band_max=ipo.price_band_max,
        issue_price=ipo.issue_price,
        lot_size=ipo.lot_size,
        min_application_amount=ipo.min_application_amount,
        issue_size_cr=ipo.issue_size_cr,
        fresh_issue_cr=ipo.fresh_issue_cr,
        ofs_amount_cr=ipo.ofs_amount_cr,
        registrar=ipo.registrar,
        drhp_url=ipo.drhp_url,
        rhp_url=ipo.rhp_url,
        status=ipo.status,
        is_demo=ipo.is_demo,
        data_source=ipo.data_source,
        source_freshness=ipo.source_freshness,
        retrieved_at=ipo.retrieved_at,
        latest_subscription=SubscriptionSummary.model_validate(latest_sub) if latest_sub else None,
        listing_price=ListingSummary.model_validate(ipo.listing_price) if ipo.listing_price else None,
    )


def _query_ipos(
    db: Session,
    search: Optional[str] = None,
    status: Optional[str] = None,
    exchange: Optional[str] = None,
    board_type: Optional[str] = None,
    sort_order: str = "desc",
) -> IPOListResponse:
    stmt = select(IPO).options(joinedload(IPO.listing_price))

    if search and search.strip():
        term = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                IPO.company_name.ilike(term),
                IPO.nse_symbol.ilike(term),
                IPO.bse_symbol.ilike(term),
                IPO.isin.ilike(term),
                IPO.industry.ilike(term),
            )
        )
    if status and status.upper() != "ALL":
        stmt = stmt.where(IPO.status == status.upper())
    if exchange and exchange.upper() != "ALL":
        stmt = stmt.where(IPO.exchange.ilike(f"%{exchange}%"))
    if board_type and board_type.upper() != "ALL":
        stmt = stmt.where(IPO.board_type == board_type.upper())

    order_fn = asc if sort_order.lower() == "asc" else desc
    stmt = stmt.order_by(order_fn(IPO.opening_date), desc(IPO.id))

    ipos = list(db.scalars(stmt).unique().all())
    items = [_to_ipo_list_item(ipo, db) for ipo in ipos]
    return IPOListResponse(
        total=len(items),
        items=items,
        contains_demo_data=any(item.is_demo for item in items),
    )


@router.get("", response_model=IPOListResponse)
def list_ipos(
    search: Optional[str] = Query(default=None, max_length=120),
    status: Optional[str] = Query(default=None),
    exchange: Optional[str] = Query(default=None),
    board_type: Optional[str] = Query(default=None),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
) -> IPOListResponse:
    """List tracked IPOs with search, status/exchange/board filters, and opening_date sort."""
    return _query_ipos(db, search=search, status=status, exchange=exchange, board_type=board_type, sort_order=sort_order)


@router.get("/upcoming", response_model=IPOListResponse)
def list_upcoming_ipos(db: Session = Depends(get_db)) -> IPOListResponse:
    return _query_ipos(db, status="UPCOMING", sort_order="asc")


@router.get("/open", response_model=IPOListResponse)
def list_open_ipos(db: Session = Depends(get_db)) -> IPOListResponse:
    return _query_ipos(db, status="OPEN", sort_order="asc")


@router.get("/listed", response_model=IPOListResponse)
def list_listed_ipos(db: Session = Depends(get_db)) -> IPOListResponse:
    return _query_ipos(db, status="LISTED", sort_order="desc")


@router.get("/{ipo_id}", response_model=IPODetailResponse)
def get_ipo_detail(ipo_id: int, db: Session = Depends(get_db)) -> IPODetailResponse:
    """Return full IPO details including financial metric count and latest research score status."""
    ipo = db.scalar(select(IPO).options(joinedload(IPO.listing_price)).where(IPO.id == ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {ipo_id} not found")

    base = _to_ipo_list_item(ipo, db)
    fin_count = db.scalar(select(func.count(IPOFinancial.id)).where(IPOFinancial.ipo_id == ipo.id)) or 0
    latest_score = db.scalar(
        select(IPOAnalysisScore)
        .where(IPOAnalysisScore.ipo_id == ipo.id)
        .order_by(desc(IPOAnalysisScore.computed_at))
        .limit(1)
    )
    docs = list(
        db.scalars(select(IPODocument).where(IPODocument.ipo_id == ipo.id).order_by(desc(IPODocument.retrieved_at)))
    )

    return IPODetailResponse(
        **base.model_dump(),
        financials_count=int(fin_count),
        analysis_classification=latest_score.classification if latest_score else "Insufficient data",
        analysis_score=latest_score.total_score if latest_score else None,
        analysis_confidence=latest_score.confidence_score if latest_score else 0.0,
        documents=[IPODocumentItem.model_validate(d) for d in docs],
    )
