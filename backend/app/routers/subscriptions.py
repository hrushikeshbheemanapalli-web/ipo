"""IPO Subscription Monitoring endpoints (history, deltas, comparison, and manual snapshot)."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IPO
from app.services.subscription_service import (
    add_manual_subscription_snapshot,
    get_ipo_subscription_history,
    get_subscription_comparison,
)

router = APIRouter(tags=["Subscriptions"])


class ManualSnapshotRequest(BaseModel):
    retail_sub: Optional[float] = Field(default=None, ge=0.0)
    nii_sub: Optional[float] = Field(default=None, ge=0.0)
    qib_sub: Optional[float] = Field(default=None, ge=0.0)
    employee_sub: Optional[float] = Field(default=None, ge=0.0)
    total_sub: Optional[float] = Field(default=None, ge=0.0)
    freshness_status: str = Field(default="delayed", pattern="^(live|delayed|final|unavailable)$")
    source_name: str = Field(default="Manual Official Exchange Check", min_length=2, max_length=100)
    snapshot_at: Optional[datetime] = None


@router.get("/api/ipos/{ipo_id}/subscription")
def get_ipo_subscription(ipo_id: int, db: Session = Depends(get_db)) -> dict:
    """Return latest subscription, historical snapshots, and deltas for an IPO."""
    ipo = db.scalar(select(IPO).where(IPO.id == ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {ipo_id} not found")
    return get_ipo_subscription_history(db, ipo)


@router.post("/api/ipos/{ipo_id}/subscription/snapshots")
def create_subscription_snapshot(
    ipo_id: int,
    payload: ManualSnapshotRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Record a new subscription snapshot (e.g. from official exchange bulletin)."""
    ipo = db.scalar(select(IPO).where(IPO.id == ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {ipo_id} not found")

    if (
        payload.retail_sub is None
        and payload.nii_sub is None
        and payload.qib_sub is None
        and payload.total_sub is None
    ):
        raise HTTPException(
            status_code=422,
            detail="Provide at least one subscription figure (retail, nii, qib, or total).",
        )

    snap = add_manual_subscription_snapshot(
        db=db,
        ipo=ipo,
        retail_sub=payload.retail_sub,
        nii_sub=payload.nii_sub,
        qib_sub=payload.qib_sub,
        employee_sub=payload.employee_sub,
        total_sub=payload.total_sub,
        freshness_status=payload.freshness_status,
        source_name=payload.source_name,
        snapshot_at=payload.snapshot_at,
    )
    return {
        "id": snap.id,
        "ipo_id": snap.ipo_id,
        "snapshot_at": snap.snapshot_at.isoformat(),
        "freshness_status": snap.freshness_status,
    }


@router.get("/api/subscriptions/comparison")
def compare_subscriptions(
    status: Optional[str] = Query(default=None),
    board_type: Optional[str] = Query(default=None),
    limit: int = Query(default=15, ge=1, le=50),
    db: Session = Depends(get_db),
) -> List[dict]:
    """Compare category-wise subscription across tracked IPOs."""
    return get_subscription_comparison(db, status=status, board_type=board_type, limit=limit)
