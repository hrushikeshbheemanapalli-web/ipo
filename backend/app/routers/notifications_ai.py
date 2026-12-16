"""Optional Telegram Notifications and Gemini AI Explanation endpoints."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import IPO
from app.services.gemini_explainer import generate_ai_explanation
from app.services.telegram_notifier import send_telegram_alert

router = APIRouter(tags=["Optional Integrations"])


class TelegramTestRequest(BaseModel):
    event_type: str = Field(default="new_ipo")
    message: str = Field(default="Test alert from IPO Intelligence (Paper Trading Only).", max_length=500)


class AIExplainRequest(BaseModel):
    ipo_id: int
    task: str = Field(
        default="explain_score",
        pattern="^(explain_ratios|summarize_documents|explain_risks|compare_valuations|explain_score)$",
    )
    compare_ipo_id: Optional[int] = None


@router.post("/api/notifications/telegram/test")
def test_telegram_notification(
    payload: TelegramTestRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Trigger an optional Telegram alert (returns safe status if unconfigured)."""
    return send_telegram_alert(db, event_type=payload.event_type, message_body=payload.message)


@router.post("/api/ai/explain")
def explain_ipo_with_ai(
    payload: AIExplainRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Generate a grounded explanation using optional Gemini API or deterministic offline fallback."""
    ipo = db.scalar(select(IPO).where(IPO.id == payload.ipo_id))
    if ipo is None:
        raise HTTPException(status_code=404, detail=f"IPO with id {payload.ipo_id} not found")

    compare_ipo = None
    if payload.compare_ipo_id is not None:
        compare_ipo = db.scalar(select(IPO).where(IPO.id == payload.compare_ipo_id))
        if compare_ipo is None:
            raise HTTPException(status_code=404, detail=f"Comparison IPO {payload.compare_ipo_id} not found")

    return generate_ai_explanation(db, ipo=ipo, task=payload.task, compare_ipo=compare_ipo)
