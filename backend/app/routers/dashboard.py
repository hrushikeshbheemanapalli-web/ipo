"""Dashboard summary aggregation endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IPO, IPOAnalysisScore, PaperPortfolio, SubscriptionSnapshot
from app.routers.system import get_data_source_statuses
from app.schemas.system import DashboardSummaryResponse, PortfolioSnapshotSummary
from app.utils.formatting import now_ist

router = APIRouter(prefix="/api/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryResponse:
    """Return aggregated dashboard counts, virtual portfolio summary, and source health."""
    total = db.scalar(select(func.count(IPO.id))) or 0
    upcoming = db.scalar(select(func.count(IPO.id)).where(IPO.status == "UPCOMING")) or 0
    open_cnt = db.scalar(select(func.count(IPO.id)).where(IPO.status == "OPEN")) or 0
    awaiting = db.scalar(select(func.count(IPO.id)).where(IPO.status == "CLOSED_AWAITING_ALLOTMENT")) or 0
    listed = db.scalar(select(func.count(IPO.id)).where(IPO.status == "LISTED")) or 0
    demo_cnt = db.scalar(select(func.count(IPO.id)).where(IPO.is_demo.is_(True))) or 0
    live_cnt = db.scalar(select(func.count(IPO.id)).where(IPO.is_demo.is_(False))) or 0

    portfolio = db.scalar(select(PaperPortfolio).limit(1))
    if portfolio is None:
        port_summary = PortfolioSnapshotSummary(
            initial_virtual_capital=5000.0,
            available_capital=5000.0,
            allocated_capital=0.0,
            realized_pnl=0.0,
            unrealized_pnl=0.0,
            total_simulated_pnl=0.0,
            portfolio_value=5000.0,
        )
    else:
        total_pnl = round(portfolio.realized_pnl + portfolio.unrealized_pnl, 2)
        port_value = round(portfolio.available_capital + portfolio.allocated_capital + portfolio.unrealized_pnl, 2)
        port_summary = PortfolioSnapshotSummary(
            initial_virtual_capital=portfolio.initial_virtual_capital,
            available_capital=portfolio.available_capital,
            allocated_capital=portfolio.allocated_capital,
            realized_pnl=portfolio.realized_pnl,
            unrealized_pnl=portfolio.unrealized_pnl,
            total_simulated_pnl=total_pnl,
            portfolio_value=port_value,
        )

    sub_rows = db.execute(
        select(SubscriptionSnapshot, IPO.company_name, IPO.board_type, IPO.is_demo)
        .join(IPO, IPO.id == SubscriptionSnapshot.ipo_id)
        .order_by(desc(SubscriptionSnapshot.snapshot_at))
        .limit(6)
    ).all()
    latest_subscriptions = [
        {
            "ipo_id": snap.ipo_id,
            "company_name": company_name,
            "board_type": board_type,
            "is_demo": is_demo,
            "retail_sub": snap.retail_sub,
            "nii_sub": snap.nii_sub,
            "qib_sub": snap.qib_sub,
            "total_sub": snap.total_sub,
            "freshness_status": snap.freshness_status,
            "source_name": snap.source_name,
            "snapshot_at": snap.snapshot_at.isoformat(),
        }
        for snap, company_name, board_type, is_demo in sub_rows
    ]

    score_rows = db.execute(
        select(IPOAnalysisScore, IPO.company_name, IPO.board_type)
        .join(IPO, IPO.id == IPOAnalysisScore.ipo_id)
        .order_by(desc(IPOAnalysisScore.computed_at))
        .limit(6)
    ).all()
    analysis_history = [
        {
            "ipo_id": score.ipo_id,
            "company_name": company_name,
            "board_type": board_type,
            "total_score": score.total_score,
            "confidence_score": score.confidence_score,
            "classification": score.classification,
            "is_demo": score.is_demo,
            "computed_at": score.computed_at.isoformat(),
        }
        for score, company_name, board_type in score_rows
    ]

    return DashboardSummaryResponse(
        paper_trading_only=True,
        server_time_ist=now_ist(),
        total_ipos_tracked=int(total),
        upcoming_ipos=int(upcoming),
        open_ipos=int(open_cnt),
        closed_awaiting_allotment=int(awaiting),
        recently_listed_ipos=int(listed),
        demo_records_count=int(demo_cnt),
        live_records_count=int(live_cnt),
        portfolio=port_summary,
        latest_subscriptions=latest_subscriptions,
        analysis_history=analysis_history,
        data_sources=get_data_source_statuses(db),
    )
