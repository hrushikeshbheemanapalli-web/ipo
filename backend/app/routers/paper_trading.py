"""Paper Trading Simulator REST API endpoints (strictly virtual simulation only)."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import desc, select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import HistoricalPerformance, IPO, ListingPrice, PaperApplication
from app.paper_trading.engine import (
    configure_virtual_capital,
    get_or_create_portfolio,
    get_portfolio_overview,
    process_paper_allotment,
    settle_paper_exit,
    submit_paper_application,
)

router = APIRouter(prefix="/api/paper", tags=["Paper Trading"])


class VirtualCapitalInitRequest(BaseModel):
    virtual_capital: float = Field(ge=100.0, le=100000000.0)
    reset_portfolio: bool = False


class PaperApplicationCreateRequest(BaseModel):
    ipo_id: int
    category: str = Field(default="RETAIL", pattern="^(RETAIL|sNII|bNII|SNII|BNII)$")
    lots_applied: int = Field(ge=1, le=5000)
    bid_price: Optional[float] = Field(default=None, gt=0)
    simulation_mode: str = Field(
        default="MANUAL",
        pattern="^(MANUAL|HISTORICAL_REPLAY|HYPOTHETICAL_SIMULATION)$",
    )
    notes: Optional[str] = Field(default=None, max_length=500)


class PaperAllotmentRequest(BaseModel):
    application_id: int
    mode: str = Field(pattern="^(MANUAL|HISTORICAL_REPLAY|HYPOTHETICAL_SIMULATION)$")
    manual_status: Optional[str] = Field(default=None, pattern="^(ALLOTTED|PARTIAL|NOT_ALLOTTED)$")
    allotted_lots: Optional[int] = Field(default=None, ge=0)
    assumed_probability: Optional[float] = Field(default=None, gt=0.0, le=1.0)
    rng_seed: Optional[int] = None


class PaperExitRequest(BaseModel):
    exit_price: Optional[float] = Field(default=None, gt=0)


@router.get("/portfolio")
def get_paper_portfolio(db: Session = Depends(get_db)) -> dict:
    """Return current virtual capital, blocked capital, realized/unrealized P&L, and holdings."""
    return get_portfolio_overview(db)


@router.post("/portfolio/initialize")
def initialize_virtual_capital(
    payload: VirtualCapitalInitRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Initialize or update the user's virtual paper trading capital (optionally resetting history)."""
    try:
        configure_virtual_capital(
            db=db,
            virtual_capital=payload.virtual_capital,
            reset_portfolio=payload.reset_portfolio,
        )
        return get_portfolio_overview(db)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/applications", status_code=201)
def create_paper_application(
    payload: PaperApplicationCreateRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Submit a simulated paper IPO application."""
    ipo = db.scalar(select(IPO).where(IPO.id == payload.ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {payload.ipo_id} not found")

    try:
        app = submit_paper_application(
            db=db,
            ipo=ipo,
            category=payload.category,
            lots_applied=payload.lots_applied,
            bid_price=payload.bid_price,
            simulation_mode=payload.simulation_mode,
            notes=payload.notes,
        )
        return {
            "id": app.id,
            "ipo_id": app.ipo_id,
            "company_name": ipo.company_name,
            "category": app.category,
            "lots_applied": app.lots_applied,
            "shares_applied": app.shares_applied,
            "bid_price": app.bid_price,
            "amount_blocked": app.amount_blocked,
            "status": app.status,
            "simulation_mode": app.simulation_mode,
            "application_date": app.application_date.isoformat(),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/applications")
def list_paper_applications(db: Session = Depends(get_db)) -> List[dict]:
    """List all paper IPO applications along with allotment & listing gain info."""
    apps = list(
        db.scalars(
            select(PaperApplication)
            .options(joinedload(PaperApplication.allotment))
            .order_by(desc(PaperApplication.application_date), desc(PaperApplication.id))
        )
    )
    results = []
    for app in apps:
        ipo = db.scalar(select(IPO).where(IPO.id == app.ipo_id))
        lp = db.scalar(select(ListingPrice).where(ListingPrice.ipo_id == app.ipo_id))
        perf = db.scalar(
            select(HistoricalPerformance).where(HistoricalPerformance.application_id == app.id).limit(1)
        )

        hypothetical_listing_val = None
        if app.allotment and app.allotment.allotted_shares > 0 and lp and lp.listing_open_price:
            hypothetical_listing_val = round(app.allotment.allotted_shares * lp.listing_open_price, 2)

        results.append(
            {
                "id": app.id,
                "ipo_id": app.ipo_id,
                "company_name": ipo.company_name if ipo else "Unknown",
                "board_type": ipo.board_type if ipo else "MAINBOARD",
                "is_demo": ipo.is_demo if ipo else False,
                "category": app.category,
                "lots_applied": app.lots_applied,
                "shares_applied": app.shares_applied,
                "bid_price": app.bid_price,
                "amount_blocked": app.amount_blocked,
                "status": app.status,
                "simulation_mode": app.simulation_mode,
                "application_date": app.application_date.isoformat(),
                "notes": app.notes,
                "listing_open_price": lp.listing_open_price if lp else None,
                "hypothetical_listing_value": hypothetical_listing_val,
                "allotment": (
                    {
                        "mode": app.allotment.mode,
                        "allotment_status": app.allotment.allotment_status,
                        "allotted_shares": app.allotment.allotted_shares,
                        "allotted_amount": app.allotment.allotted_amount,
                        "refund_amount": app.allotment.refund_amount,
                        "assumed_probability": app.allotment.assumed_probability,
                        "disclosure_note": app.allotment.disclosure_note,
                        "allotted_at": app.allotment.allotted_at.isoformat(),
                    }
                    if app.allotment
                    else None
                ),
                "exit_summary": (
                    {
                        "exit_price": perf.exit_price,
                        "gross_pnl": perf.gross_pnl,
                        "estimated_net_pnl": perf.estimated_net_pnl,
                        "cost_disclosure": perf.cost_disclosure,
                    }
                    if perf
                    else None
                ),
            }
        )
    return results


@router.post("/allotments")
def process_allotment(
    payload: PaperAllotmentRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Process allotment for a submitted paper application using one of 3 explicit modes."""
    app = db.scalar(select(PaperApplication).where(PaperApplication.id == payload.application_id))
    if app is None:
        raise HTTPException(status_code=404, detail=f"Paper application {payload.application_id} not found")

    try:
        allotment = process_paper_allotment(
            db=db,
            application=app,
            mode=payload.mode,
            manual_status=payload.manual_status,
            allotted_lots=payload.allotted_lots,
            assumed_probability=payload.assumed_probability,
            rng_seed=payload.rng_seed,
        )
        return {
            "application_id": app.id,
            "mode": allotment.mode,
            "allotment_status": allotment.allotment_status,
            "allotted_shares": allotment.allotted_shares,
            "allotted_amount": allotment.allotted_amount,
            "refund_amount": allotment.refund_amount,
            "assumed_probability": allotment.assumed_probability,
            "disclosure_note": allotment.disclosure_note,
            "allotted_at": allotment.allotted_at.isoformat(),
        }
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/applications/{application_id}/exit")
def exit_paper_position(
    application_id: int,
    payload: PaperExitRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Record simulated listing/exit price and compute gross vs estimated net P&L."""
    app = db.scalar(
        select(PaperApplication)
        .options(joinedload(PaperApplication.allotment))
        .where(PaperApplication.id == application_id)
    )
    if app is None:
        raise HTTPException(status_code=404, detail=f"Paper application {application_id} not found")

    try:
        return settle_paper_exit(db=db, application=app, exit_price=payload.exit_price)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/applications/{application_id}/cancel")
def cancel_paper_application(application_id: int, db: Session = Depends(get_db)) -> dict:
    """Cancel a SUBMITTED paper application and release blocked virtual capital."""
    app = db.scalar(select(PaperApplication).where(PaperApplication.id == application_id))
    if app is None:
        raise HTTPException(status_code=404, detail=f"Paper application {application_id} not found")
    if app.status != "SUBMITTED":
        raise HTTPException(status_code=422, detail="Only SUBMITTED applications can be cancelled.")

    portfolio = get_or_create_portfolio(db)
    portfolio.available_capital = round(portfolio.available_capital + app.amount_blocked, 2)
    portfolio.allocated_capital = round(max(0.0, portfolio.allocated_capital - app.amount_blocked), 2)
    app.status = "CANCELLED"
    db.commit()
    return {"application_id": app.id, "status": app.status, "refunded": app.amount_blocked}
