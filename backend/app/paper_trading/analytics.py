"""Listing performance tracking (1D/1W/1M/3M) and virtual portfolio analytics."""

from collections import defaultdict
from typing import Any, Dict, List, Optional

from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from app.models import HistoricalPerformance, IPO, ListingPrice, PaperApplication
from app.paper_trading.engine import COST_DISCLOSURE, get_or_create_portfolio
from app.utils.formatting import now_ist


def _pct_return(price: Optional[float], issue_price: Optional[float]) -> Optional[float]:
    if price is None or issue_price is None or issue_price <= 0:
        return None
    return round(((price - issue_price) / issue_price) * 100.0, 2)


def get_listing_performance_list(
    db: Session,
    board_type: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Return listed/tracked IPOs with issue price, listing gain %, and 1D/1W/1M/3M returns."""
    stmt = select(IPO).order_by(desc(IPO.listing_date), desc(IPO.opening_date), desc(IPO.id))
    if board_type and board_type.upper() != "ALL":
        stmt = stmt.where(IPO.board_type == board_type.upper())

    rows: List[Dict[str, Any]] = []
    for ipo in db.scalars(stmt):
        lp = db.scalar(select(ListingPrice).where(ListingPrice.ipo_id == ipo.id))
        if lp is None and ipo.status != "LISTED":
            continue

        issue_p = (lp.issue_price if lp else None) or ipo.issue_price
        open_p = lp.listing_open_price if lp else None
        close_1d = lp.first_day_close_price if lp else None
        p_1w = lp.one_week_price if lp else None
        p_1m = lp.one_month_price if lp else None
        p_3m = lp.three_month_price if lp else None

        gain_pct = (
            lp.listing_gain_pct
            if lp and lp.listing_gain_pct is not None
            else _pct_return(open_p, issue_p)
        )

        rows.append(
            {
                "ipo_id": ipo.id,
                "company_name": ipo.company_name,
                "nse_symbol": ipo.nse_symbol,
                "board_type": ipo.board_type,
                "listing_date": ipo.listing_date.isoformat() if ipo.listing_date else None,
                "is_demo": ipo.is_demo,
                "issue_price": issue_p,
                "listing_open_price": open_p,
                "listing_gain_pct": gain_pct,
                "first_day_close_price": close_1d,
                "first_day_close_pct": _pct_return(close_1d, issue_p),
                "one_week_price": p_1w,
                "one_week_pct": _pct_return(p_1w, issue_p),
                "one_month_price": p_1m,
                "one_month_pct": _pct_return(p_1m, issue_p),
                "three_month_price": p_3m,
                "three_month_pct": _pct_return(p_3m, issue_p),
                "source_name": lp.source_name if lp else ipo.data_source,
                "freshness_status": lp.freshness_status if lp else "unavailable",
                "retrieved_at": (lp.retrieved_at if lp else ipo.retrieved_at).isoformat(),
            }
        )
        if len(rows) >= limit:
            break
    return rows


def upsert_listing_prices(
    db: Session,
    ipo: IPO,
    issue_price: Optional[float] = None,
    listing_open_price: Optional[float] = None,
    first_day_close_price: Optional[float] = None,
    one_week_price: Optional[float] = None,
    one_month_price: Optional[float] = None,
    three_month_price: Optional[float] = None,
    source_name: str = "Manual Exchange Check",
    freshness_status: str = "manual",
) -> ListingPrice:
    """Create or update post-listing milestone prices and recompute listing_gain_pct."""
    lp = db.scalar(select(ListingPrice).where(ListingPrice.ipo_id == ipo.id))
    now = now_ist()
    if lp is None:
        lp = ListingPrice(
            ipo_id=ipo.id,
            issue_price=issue_price if issue_price is not None else ipo.issue_price,
            source_name=source_name,
            freshness_status=freshness_status,
            retrieved_at=now,
        )
        db.add(lp)

    if issue_price is not None:
        lp.issue_price = issue_price
    if listing_open_price is not None:
        lp.listing_open_price = listing_open_price
    if first_day_close_price is not None:
        lp.first_day_close_price = first_day_close_price
    if one_week_price is not None:
        lp.one_week_price = one_week_price
    if one_month_price is not None:
        lp.one_month_price = one_month_price
    if three_month_price is not None:
        lp.three_month_price = three_month_price

    lp.listing_gain_pct = _pct_return(lp.listing_open_price, lp.issue_price)
    lp.source_name = source_name
    lp.freshness_status = freshness_status
    lp.retrieved_at = now
    db.commit()
    db.refresh(lp)
    return lp


def compute_portfolio_performance(db: Session) -> Dict[str, Any]:
    """
    Compute complete simulated portfolio performance metrics:
      - Virtual capital, available, allocated, total simulated P&L
      - IPO-wise performance, monthly performance
      - Win/loss ratio, average listing gain %, worst hypothetical loss, max drawdown
    """
    portfolio = get_or_create_portfolio(db)
    perfs = list(
        db.scalars(
            select(HistoricalPerformance).order_by(
                asc(HistoricalPerformance.snapshot_date), asc(HistoricalPerformance.id)
            )
        )
    )

    ipo_wise: List[Dict[str, Any]] = []
    monthly_map: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {"month": "", "gross_pnl": 0.0, "estimated_net_pnl": 0.0, "trades": 0, "ending_value": 0.0}
    )

    win_count = 0
    loss_count = 0
    total_gross_pnl = 0.0
    listing_gains: List[float] = []
    worst_loss = 0.0

    # Equity curve starts at initial_virtual_capital
    equity_curve: List[Dict[str, Any]] = [
        {"label": "Start", "portfolio_value": portfolio.initial_virtual_capital}
    ]

    for p in perfs:
        ipo = db.scalar(select(IPO).where(IPO.id == p.ipo_id)) if p.ipo_id else None
        app = db.scalar(select(PaperApplication).where(PaperApplication.id == p.application_id)) if p.application_id else None

        gain_pct: Optional[float] = None
        if app and p.exit_price and app.bid_price > 0:
            gain_pct = round(((p.exit_price - app.bid_price) / app.bid_price) * 100.0, 2)
            listing_gains.append(gain_pct)

        total_gross_pnl += p.gross_pnl
        if p.estimated_net_pnl > 0:
            win_count += 1
        elif p.estimated_net_pnl < 0:
            loss_count += 1
            if p.estimated_net_pnl < worst_loss:
                worst_loss = p.estimated_net_pnl

        ipo_wise.append(
            {
                "ipo_id": p.ipo_id,
                "company_name": ipo.company_name if ipo else "Unknown",
                "is_demo": ipo.is_demo if ipo else False,
                "snapshot_date": p.snapshot_date.isoformat(),
                "buy_price": app.bid_price if app else None,
                "exit_price": p.exit_price,
                "listing_gain_pct": gain_pct,
                "gross_pnl": round(p.gross_pnl, 2),
                "estimated_net_pnl": round(p.estimated_net_pnl, 2),
            }
        )

        month_key = p.snapshot_date.strftime("%Y-%m")
        m_entry = monthly_map[month_key]
        m_entry["month"] = p.snapshot_date.strftime("%b %Y")
        m_entry["gross_pnl"] = round(m_entry["gross_pnl"] + p.gross_pnl, 2)
        m_entry["estimated_net_pnl"] = round(m_entry["estimated_net_pnl"] + p.estimated_net_pnl, 2)
        m_entry["trades"] += 1
        m_entry["ending_value"] = round(p.portfolio_value, 2)

        equity_curve.append(
            {
                "label": f"{ipo.nse_symbol or (ipo.company_name[:8] if ipo else 'Exit')} ({p.snapshot_date.strftime('%d %b')})",
                "portfolio_value": round(p.portfolio_value, 2),
            }
        )

    # Max drawdown from equity curve
    peak = portfolio.initial_virtual_capital
    max_dd_inr = 0.0
    max_dd_pct = 0.0
    for pt in equity_curve:
        val = pt["portfolio_value"]
        if val > peak:
            peak = val
        dd_inr = round(peak - val, 2)
        dd_pct = round((dd_inr / peak) * 100.0, 2) if peak > 0 else 0.0
        if dd_inr > max_dd_inr:
            max_dd_inr = dd_inr
        if dd_pct > max_dd_pct:
            max_dd_pct = dd_pct

    total_trades = win_count + loss_count
    win_rate_pct = round((win_count / total_trades) * 100.0, 1) if total_trades > 0 else None
    win_loss_ratio = (
        round(win_count / loss_count, 2)
        if loss_count > 0
        else (float(win_count) if win_count > 0 else None)
    )
    avg_listing_gain_pct = (
        round(sum(listing_gains) / len(listing_gains), 2) if listing_gains else None
    )

    total_sim_pnl = round(portfolio.realized_pnl + portfolio.unrealized_pnl, 2)
    portfolio_val = round(
        portfolio.available_capital + portfolio.allocated_capital + portfolio.unrealized_pnl, 2
    )

    return {
        "paper_trading_only": True,
        "simulation_disclaimer": (
            "Simulated paper trading analytics only — does not represent actual money earned."
        ),
        "cost_disclosure": COST_DISCLOSURE,
        "virtual_capital": portfolio.initial_virtual_capital,
        "available_virtual_capital": portfolio.available_capital,
        "total_amount_allocated": portfolio.allocated_capital,
        "portfolio_value": portfolio_val,
        "total_gross_pnl": round(total_gross_pnl, 2),
        "realized_net_pnl": portfolio.realized_pnl,
        "unrealized_pnl": portfolio.unrealized_pnl,
        "total_hypothetical_pnl": total_sim_pnl,
        "closed_trades_count": len(perfs),
        "win_count": win_count,
        "loss_count": loss_count,
        "win_rate_pct": win_rate_pct,
        "win_loss_ratio": win_loss_ratio,
        "average_listing_gain_pct": avg_listing_gain_pct,
        "worst_hypothetical_loss": round(worst_loss, 2),
        "max_drawdown_inr": max_dd_inr,
        "max_drawdown_pct": max_dd_pct,
        "ipo_wise_performance": ipo_wise,
        "monthly_performance": list(monthly_map.values()),
        "equity_curve": equity_curve,
    }
