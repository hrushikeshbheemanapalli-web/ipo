"""Subscription monitoring service: historical timeline, deltas, and multi-IPO comparison."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import asc, desc, select
from sqlalchemy.orm import Session

from app.models import IPO, SubscriptionSnapshot
from app.utils.formatting import IST, now_ist


def get_ipo_subscription_history(db: Session, ipo: IPO) -> Dict[str, Any]:
    """Return latest snapshot, ordered timeline, and snapshot-to-snapshot changes."""
    rows = list(
        db.scalars(
            select(SubscriptionSnapshot)
            .where(SubscriptionSnapshot.ipo_id == ipo.id)
            .order_by(asc(SubscriptionSnapshot.snapshot_at), asc(SubscriptionSnapshot.id))
        )
    )

    history: List[Dict[str, Any]] = []
    prev: Optional[SubscriptionSnapshot] = None
    for row in rows:
        def _delta(curr: Optional[float], old: Optional[float]) -> Optional[float]:
            if curr is None or old is None:
                return None
            return round(curr - old, 2)

        history.append(
            {
                "id": row.id,
                "retail_sub": row.retail_sub,
                "nii_sub": row.nii_sub,
                "qib_sub": row.qib_sub,
                "employee_sub": row.employee_sub,
                "total_sub": row.total_sub,
                "retail_delta": _delta(row.retail_sub, prev.retail_sub if prev else None),
                "nii_delta": _delta(row.nii_sub, prev.nii_sub if prev else None),
                "qib_delta": _delta(row.qib_sub, prev.qib_sub if prev else None),
                "total_delta": _delta(row.total_sub, prev.total_sub if prev else None),
                "freshness_status": row.freshness_status,
                "source_name": row.source_name,
                "snapshot_at": row.snapshot_at.isoformat(),
            }
        )
        prev = row

    latest = history[-1] if history else {
        "id": None,
        "retail_sub": None,
        "nii_sub": None,
        "qib_sub": None,
        "employee_sub": None,
        "total_sub": None,
        "retail_delta": None,
        "nii_delta": None,
        "qib_delta": None,
        "total_delta": None,
        "freshness_status": "unavailable",
        "source_name": "Unavailable",
        "snapshot_at": None,
    }

    return {
        "ipo_id": ipo.id,
        "company_name": ipo.company_name,
        "nse_symbol": ipo.nse_symbol,
        "board_type": ipo.board_type,
        "status": ipo.status,
        "is_demo": ipo.is_demo,
        "latest": latest,
        "snapshot_count": len(history),
        "history": history,
    }


def add_manual_subscription_snapshot(
    db: Session,
    ipo: IPO,
    retail_sub: Optional[float],
    nii_sub: Optional[float],
    qib_sub: Optional[float],
    employee_sub: Optional[float],
    total_sub: Optional[float],
    freshness_status: str = "delayed",
    source_name: str = "Manual Entry",
    snapshot_at: Optional[datetime] = None,
) -> SubscriptionSnapshot:
    """Persist a new historical subscription snapshot with honest freshness attribution."""
    ts = snapshot_at or now_ist()
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=IST)
    snap = SubscriptionSnapshot(
        ipo_id=ipo.id,
        retail_sub=retail_sub,
        nii_sub=nii_sub,
        qib_sub=qib_sub,
        employee_sub=employee_sub,
        total_sub=total_sub,
        freshness_status=freshness_status,
        source_name=source_name,
        snapshot_at=ts,
    )
    db.add(snap)
    db.commit()
    db.refresh(snap)
    return snap


def get_subscription_comparison(
    db: Session,
    status: Optional[str] = None,
    board_type: Optional[str] = None,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Return latest subscription figures across tracked IPOs for side-by-side comparison."""
    stmt = select(IPO).order_by(desc(IPO.opening_date), desc(IPO.id))
    if status and status.upper() != "ALL":
        stmt = stmt.where(IPO.status == status.upper())
    if board_type and board_type.upper() != "ALL":
        stmt = stmt.where(IPO.board_type == board_type.upper())

    ipos = list(db.scalars(stmt))
    results: List[Dict[str, Any]] = []
    for ipo in ipos:
        latest = db.scalar(
            select(SubscriptionSnapshot)
            .where(SubscriptionSnapshot.ipo_id == ipo.id)
            .order_by(desc(SubscriptionSnapshot.snapshot_at), desc(SubscriptionSnapshot.id))
            .limit(1)
        )
        if latest is None:
            continue
        results.append(
            {
                "ipo_id": ipo.id,
                "company_name": ipo.company_name,
                "nse_symbol": ipo.nse_symbol,
                "board_type": ipo.board_type,
                "status": ipo.status,
                "is_demo": ipo.is_demo,
                "retail_sub": latest.retail_sub,
                "nii_sub": latest.nii_sub,
                "qib_sub": latest.qib_sub,
                "employee_sub": latest.employee_sub,
                "total_sub": latest.total_sub,
                "freshness_status": latest.freshness_status,
                "source_name": latest.source_name,
                "snapshot_at": latest.snapshot_at.isoformat(),
            }
        )
        if len(results) >= limit:
            break
    return results
