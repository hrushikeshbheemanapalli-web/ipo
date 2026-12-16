"""Paper Trading Engine: virtual capital, lot/category validation, 3-mode allotment, and P&L."""

import random
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models import (
    HistoricalPerformance,
    IPO,
    ListingPrice,
    PaperAllotment,
    PaperApplication,
    PaperPortfolio,
    SubscriptionSnapshot,
    UserSetting,
)
from app.utils.formatting import now_ist

COST_DISCLOSURE = (
    "Estimated net P&L deducts indicative sell-side equity delivery charges: "
    "STT (0.10% on sell value), Exchange txn fee (0.00297%), SEBI fee (0.0001%), "
    "DP charge (₹15.93), and 18% GST on exchange/SEBI fees. "
    "Excludes short-term/long-term capital gains tax and bank ASBA fees."
)


def get_or_create_portfolio(db: Session) -> PaperPortfolio:
    portfolio = db.scalar(select(PaperPortfolio).limit(1))
    if portfolio is None:
        setting = db.scalar(select(UserSetting).limit(1))
        cap = setting.virtual_capital if setting else 5000.0
        portfolio = PaperPortfolio(
            initial_virtual_capital=cap,
            available_capital=cap,
            allocated_capital=0.0,
            realized_pnl=0.0,
            unrealized_pnl=0.0,
        )
        db.add(portfolio)
        db.flush()
    return portfolio


def configure_virtual_capital(
    db: Session,
    virtual_capital: float,
    reset_portfolio: bool = False,
) -> PaperPortfolio:
    """Set or reset virtual capital from user input."""
    if virtual_capital < 100.0:
        raise ValueError("Virtual capital must be at least ₹100.00.")

    portfolio = get_or_create_portfolio(db)
    setting = db.scalar(select(UserSetting).limit(1))

    if reset_portfolio:
        # Clear previous paper applications/allotments/performance cleanly
        for app in db.scalars(select(PaperApplication)):
            db.delete(app)
        for perf in db.scalars(select(HistoricalPerformance)):
            db.delete(perf)
        portfolio.initial_virtual_capital = round(virtual_capital, 2)
        portfolio.available_capital = round(virtual_capital, 2)
        portfolio.allocated_capital = 0.0
        portfolio.realized_pnl = 0.0
        portfolio.unrealized_pnl = 0.0
    else:
        if virtual_capital < portfolio.allocated_capital:
            raise ValueError(
                f"Virtual capital (₹{virtual_capital:,.2f}) cannot be less than currently blocked capital (₹{portfolio.allocated_capital:,.2f})."
            )
        delta = virtual_capital - portfolio.initial_virtual_capital
        new_available = portfolio.available_capital + delta
        if new_available < 0:
            raise ValueError("Adjusted available virtual capital cannot be negative.")
        portfolio.initial_virtual_capital = round(virtual_capital, 2)
        portfolio.available_capital = round(new_available, 2)

    if setting is not None:
        setting.virtual_capital = round(virtual_capital, 2)

    db.commit()
    db.refresh(portfolio)
    return portfolio


def validate_category_and_amount(
    ipo: IPO,
    category: str,
    lots_applied: int,
    bid_price: Optional[float] = None,
) -> Dict[str, Any]:
    """Validate lot size, price band, and Indian IPO category investment limits."""
    if lots_applied < 1:
        raise ValueError("Lots applied must be at least 1.")
    if ipo.lot_size is None or ipo.lot_size <= 0:
        raise ValueError(f"Lot size is unavailable for {ipo.company_name}; cannot simulate application.")

    resolved_price = bid_price
    if resolved_price is None:
        resolved_price = ipo.issue_price if ipo.issue_price is not None else ipo.price_band_max
    if resolved_price is None or resolved_price <= 0:
        raise ValueError(f"Issue price / price band is unavailable for {ipo.company_name}.")

    if ipo.price_band_min is not None and ipo.price_band_max is not None:
        if resolved_price < ipo.price_band_min or resolved_price > ipo.price_band_max:
            raise ValueError(
                f"Bid price ₹{resolved_price:.2f} must be within price band ₹{ipo.price_band_min:.2f} – ₹{ipo.price_band_max:.2f}."
            )

    shares_applied = lots_applied * ipo.lot_size
    amount_blocked = round(shares_applied * resolved_price, 2)
    cat = category.strip().upper()

    if cat == "RETAIL":
        if ipo.board_type == "MAINBOARD" and amount_blocked > 200000.0:
            raise ValueError(
                f"Mainboard RETAIL limit is ₹2,00,000 (your order is ₹{amount_blocked:,.2f}). Use sNII or bNII category."
            )
    elif cat == "SNII":
        if amount_blocked <= 200000.0 or amount_blocked > 1000000.0:
            raise ValueError(
                f"sNII (Small NII) requires application > ₹2,00,000 and ≤ ₹10,00,000 (your order is ₹{amount_blocked:,.2f})."
            )
    elif cat == "BNII":
        if amount_blocked <= 1000000.0:
            raise ValueError(
                f"bNII (Big NII) requires application > ₹10,00,000 (your order is ₹{amount_blocked:,.2f})."
            )
    else:
        raise ValueError("Category must be RETAIL, sNII, or bNII.")

    return {
        "category": "sNII" if cat == "SNII" else ("bNII" if cat == "BNII" else "RETAIL"),
        "lots_applied": lots_applied,
        "shares_applied": shares_applied,
        "bid_price": round(resolved_price, 2),
        "amount_blocked": amount_blocked,
    }


def submit_paper_application(
    db: Session,
    ipo: IPO,
    category: str,
    lots_applied: int,
    bid_price: Optional[float] = None,
    simulation_mode: str = "MANUAL",
    notes: Optional[str] = None,
) -> PaperApplication:
    """Create a virtual IPO application after validating lot size, category limits, and virtual capital."""
    mode = simulation_mode.strip().upper()
    if mode not in ("MANUAL", "HISTORICAL_REPLAY", "HYPOTHETICAL_SIMULATION"):
        raise ValueError("simulation_mode must be MANUAL, HISTORICAL_REPLAY, or HYPOTHETICAL_SIMULATION.")

    if mode != "HISTORICAL_REPLAY" and ipo.status not in ("OPEN", "UPCOMING"):
        # Allow historical replay on LISTED IPOs, otherwise warn clearly
        if ipo.status == "LISTED":
            raise ValueError(
                f"{ipo.company_name} is already LISTED. Select 'HISTORICAL_REPLAY' mode to backtest/replay this IPO."
            )
        raise ValueError(f"Cannot apply to IPO with status '{ipo.status}'.")

    validated = validate_category_and_amount(ipo, category, lots_applied, bid_price)
    portfolio = get_or_create_portfolio(db)

    if validated["amount_blocked"] > portfolio.available_capital:
        raise ValueError(
            f"Insufficient virtual capital: this {validated['lots_applied']}-lot application requires "
            f"₹{validated['amount_blocked']:,.2f}, but available virtual capital is ₹{portfolio.available_capital:,.2f}."
        )

    portfolio.available_capital = round(portfolio.available_capital - validated["amount_blocked"], 2)
    portfolio.allocated_capital = round(portfolio.allocated_capital + validated["amount_blocked"], 2)

    app = PaperApplication(
        ipo_id=ipo.id,
        category=validated["category"],
        lots_applied=validated["lots_applied"],
        shares_applied=validated["shares_applied"],
        bid_price=validated["bid_price"],
        amount_blocked=validated["amount_blocked"],
        application_date=now_ist(),
        status="SUBMITTED",
        simulation_mode=mode,
        notes=notes,
    )
    db.add(app)
    db.commit()
    db.refresh(app)
    return app


def process_paper_allotment(
    db: Session,
    application: PaperApplication,
    mode: str,
    manual_status: Optional[str] = None,
    allotted_lots: Optional[int] = None,
    assumed_probability: Optional[float] = None,
    rng_seed: Optional[int] = None,
) -> PaperAllotment:
    """
    Settle allotment for a SUBMITTED paper application across 3 explicit modes:
      - MANUAL: user enters published allotment result (ALLOTTED / PARTIAL / NOT_ALLOTTED)
      - HISTORICAL_REPLAY: user replays known outcome or derives basis from recorded IPO subscription
      - HYPOTHETICAL_SIMULATION: probabilistic simulation with explicit probability disclosure
    """
    if application.status != "SUBMITTED":
        raise ValueError(f"Application #{application.id} already processed (status: {application.status}).")

    mode_u = mode.strip().upper()
    if mode_u not in ("MANUAL", "HISTORICAL_REPLAY", "HYPOTHETICAL_SIMULATION"):
        raise ValueError("Allotment mode must be MANUAL, HISTORICAL_REPLAY, or HYPOTHETICAL_SIMULATION.")

    ipo = db.scalar(select(IPO).where(IPO.id == application.ipo_id))
    if ipo is None or ipo.lot_size is None:
        raise ValueError("Associated IPO or lot size missing.")

    portfolio = get_or_create_portfolio(db)
    prob_used: Optional[float] = None

    if mode_u == "MANUAL":
        if not manual_status:
            raise ValueError("manual_status (ALLOTTED, PARTIAL, or NOT_ALLOTTED) is required in MANUAL mode.")
        st = manual_status.strip().upper()
        if st == "ALLOTTED":
            allotted_shares = application.shares_applied
        elif st == "PARTIAL":
            if allotted_lots is None or allotted_lots < 1 or allotted_lots >= application.lots_applied:
                raise ValueError("PARTIAL allotment requires 1 <= allotted_lots < lots_applied.")
            allotted_shares = allotted_lots * ipo.lot_size
        elif st == "NOT_ALLOTTED":
            allotted_shares = 0
        else:
            raise ValueError("manual_status must be ALLOTTED, PARTIAL, or NOT_ALLOTTED.")
        disclosure = "Manual allotment entered by user from published registrar outcome."

    elif mode_u == "HISTORICAL_REPLAY":
        st = (manual_status or "ALLOTTED").strip().upper()
        if st == "ALLOTTED":
            allotted_shares = ipo.lot_size if application.lots_applied > 1 else application.shares_applied
            st = "PARTIAL" if allotted_shares < application.shares_applied else "ALLOTTED"
        elif st == "PARTIAL":
            lots = allotted_lots or 1
            allotted_shares = min(lots, application.lots_applied) * ipo.lot_size
        elif st == "NOT_ALLOTTED":
            allotted_shares = 0
        else:
            raise ValueError("manual_status for HISTORICAL_REPLAY must be ALLOTTED, PARTIAL, or NOT_ALLOTTED.")
        disclosure = (
            f"Historical Replay mode for {ipo.company_name} ({'DEMO' if ipo.is_demo else 'Historical'}) "
            "— reproduces a chosen historical allotment outcome for study."
        )

    else:  # HYPOTHETICAL_SIMULATION
        if assumed_probability is None:
            latest_sub = db.scalar(
                select(SubscriptionSnapshot)
                .where(SubscriptionSnapshot.ipo_id == ipo.id)
                .order_by(desc(SubscriptionSnapshot.snapshot_at))
                .limit(1)
            )
            cat_sub = None
            if latest_sub:
                cat_sub = (
                    latest_sub.retail_sub
                    if application.category == "RETAIL"
                    else latest_sub.nii_sub
                ) or latest_sub.total_sub
            prob_used = round(min(1.0, 1.0 / max(1.0, float(cat_sub or 1.0))), 4)
        else:
            if assumed_probability <= 0.0 or assumed_probability > 1.0:
                raise ValueError("assumed_probability must be in (0.0, 1.0].")
            prob_used = round(assumed_probability, 4)

        rng = random.Random(rng_seed) if rng_seed is not None else random.Random()
        won = rng.random() <= prob_used
        if won:
            # In oversubscribed retail IPOs, lottery typically allots 1 lot
            if prob_used < 0.99 and application.lots_applied > 1:
                allotted_shares = ipo.lot_size
                st = "PARTIAL"
            else:
                allotted_shares = application.shares_applied
                st = "ALLOTTED"
        else:
            allotted_shares = 0
            st = "NOT_ALLOTTED"

        disclosure = (
            f"HYPOTHETICAL SIMULATION ONLY (assumed probability {prob_used * 100:.2f}%): "
            "simulated random outcome — NOT an actual registrar allotment."
        )

    allotted_amount = round(allotted_shares * application.bid_price, 2)
    refund_amount = round(application.amount_blocked - allotted_amount, 2)

    # Release unallotted/refunded blocked capital back to available_capital
    portfolio.available_capital = round(portfolio.available_capital + refund_amount, 2)
    portfolio.allocated_capital = round(max(0.0, portfolio.allocated_capital - refund_amount), 2)

    application.status = st
    allotment = PaperAllotment(
        application_id=application.id,
        mode=mode_u,
        allotment_status=st,
        allotted_shares=allotted_shares,
        allotted_amount=allotted_amount,
        refund_amount=refund_amount,
        assumed_probability=prob_used,
        disclosure_note=disclosure,
        allotted_at=now_ist(),
    )
    db.add(allotment)
    db.commit()
    db.refresh(allotment)
    return allotment


def calculate_sell_charges(sell_value: float) -> float:
    """Calculate indicative Indian equity delivery sell-side transaction charges."""
    if sell_value <= 0:
        return 0.0
    stt = sell_value * 0.001  # 0.1% STT on delivery sell
    exchange_txn = sell_value * 0.0000297  # ~0.00297% NSE equity delivery
    sebi_fee = sell_value * 0.000001  # ₹10 per crore
    dp_charge = 15.93  # standard CDSL/NSDL DP sell charge incl GST
    gst_on_fees = (exchange_txn + sebi_fee) * 0.18
    return round(stt + exchange_txn + sebi_fee + dp_charge + gst_on_fees, 2)


def settle_paper_exit(
    db: Session,
    application: PaperApplication,
    exit_price: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Record hypothetical listing/exit sale for an allotted paper application.
    Separates gross P&L from estimated net P&L with explicit transaction cost disclosure.
    """
    if application.status not in ("ALLOTTED", "PARTIAL"):
        raise ValueError("Only ALLOTTED or PARTIAL applications can be exited.")
    if application.allotment is None or application.allotment.allotted_shares <= 0:
        raise ValueError("No allotted shares found for this application.")

    ipo = db.scalar(select(IPO).where(IPO.id == application.ipo_id))
    if ipo is None:
        raise ValueError("Associated IPO not found.")

    resolved_exit = exit_price
    if resolved_exit is None:
        lp = db.scalar(select(ListingPrice).where(ListingPrice.ipo_id == ipo.id))
        if lp is not None:
            resolved_exit = lp.listing_open_price or lp.first_day_close_price
    if resolved_exit is None or resolved_exit <= 0:
        raise ValueError("Provide a valid exit_price (no listing price is recorded for this IPO).")

    allotted_shares = application.allotment.allotted_shares
    cost_basis = application.allotment.allotted_amount
    sell_value = round(allotted_shares * resolved_exit, 2)
    gross_pnl = round(sell_value - cost_basis, 2)
    est_charges = calculate_sell_charges(sell_value)
    estimated_net_pnl = round(gross_pnl - est_charges, 2)
    listing_gain_pct = round(((resolved_exit - application.bid_price) / application.bid_price) * 100.0, 2)

    portfolio = get_or_create_portfolio(db)
    portfolio.allocated_capital = round(max(0.0, portfolio.allocated_capital - cost_basis), 2)
    portfolio.available_capital = round(portfolio.available_capital + cost_basis + estimated_net_pnl, 2)
    portfolio.realized_pnl = round(portfolio.realized_pnl + estimated_net_pnl, 2)

    application.status = "EXITED"
    new_portfolio_value = round(portfolio.available_capital + portfolio.allocated_capital, 2)

    perf = HistoricalPerformance(
        application_id=application.id,
        ipo_id=ipo.id,
        snapshot_date=now_ist().date(),
        portfolio_value=new_portfolio_value,
        gross_pnl=gross_pnl,
        estimated_net_pnl=estimated_net_pnl,
        exit_price=round(resolved_exit, 2),
        cost_disclosure=COST_DISCLOSURE,
        notes=f"Paper exit for {ipo.company_name} ({allotted_shares} shares @ ₹{resolved_exit:.2f})",
    )
    db.add(perf)
    db.commit()

    return {
        "application_id": application.id,
        "ipo_id": ipo.id,
        "company_name": ipo.company_name,
        "allotted_shares": allotted_shares,
        "issue_or_bid_price": application.bid_price,
        "exit_price": round(resolved_exit, 2),
        "listing_gain_pct": listing_gain_pct,
        "sell_value": sell_value,
        "gross_pnl": gross_pnl,
        "estimated_charges": est_charges,
        "estimated_net_pnl": estimated_net_pnl,
        "cost_disclosure": COST_DISCLOSURE,
        "portfolio_value": new_portfolio_value,
    }


def get_portfolio_overview(db: Session) -> Dict[str, Any]:
    """Return full virtual portfolio summary including unrealized value on open allotted holdings."""
    portfolio = get_or_create_portfolio(db)
    apps = list(db.scalars(select(PaperApplication).order_by(desc(PaperApplication.application_date))))

    unrealized_pnl = 0.0
    open_holdings: List[Dict[str, Any]] = []
    for app in apps:
        if app.status in ("ALLOTTED", "PARTIAL") and app.allotment and app.allotment.allotted_shares > 0:
            ipo = db.scalar(select(IPO).where(IPO.id == app.ipo_id))
            lp = db.scalar(select(ListingPrice).where(ListingPrice.ipo_id == app.ipo_id)) if ipo else None
            ltp = (
                (lp.first_day_close_price or lp.listing_open_price)
                if lp is not None
                else None
            )
            current_val = (
                round(app.allotment.allotted_shares * ltp, 2)
                if ltp is not None
                else app.allotment.allotted_amount
            )
            pnl = round(current_val - app.allotment.allotted_amount, 2)
            unrealized_pnl += pnl
            open_holdings.append(
                {
                    "application_id": app.id,
                    "ipo_id": app.ipo_id,
                    "company_name": ipo.company_name if ipo else "Unknown",
                    "allotted_shares": app.allotment.allotted_shares,
                    "buy_price": app.bid_price,
                    "reference_price": ltp,
                    "invested_amount": app.allotment.allotted_amount,
                    "current_value": current_val,
                    "unrealized_pnl": pnl,
                    "allotment_mode": app.allotment.mode,
                }
            )

    portfolio.unrealized_pnl = round(unrealized_pnl, 2)
    db.commit()

    total_value = round(
        portfolio.available_capital + portfolio.allocated_capital + portfolio.unrealized_pnl, 2
    )
    total_pnl = round(portfolio.realized_pnl + portfolio.unrealized_pnl, 2)

    return {
        "paper_trading_only": True,
        "initial_virtual_capital": portfolio.initial_virtual_capital,
        "available_capital": portfolio.available_capital,
        "allocated_capital": portfolio.allocated_capital,
        "realized_pnl": portfolio.realized_pnl,
        "unrealized_pnl": portfolio.unrealized_pnl,
        "total_simulated_pnl": total_pnl,
        "portfolio_value": total_value,
        "applications_count": len(apps),
        "open_holdings": open_holdings,
        "cost_disclosure": COST_DISCLOSURE,
        "updated_at": portfolio.updated_at.isoformat(),
    }
