"""Optional Telegram notification service (gracefully disabled when token is absent)."""

from typing import Any, Dict, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import UserSetting
from app.utils.formatting import now_ist

SUPPORTED_EVENTS = {
    "new_ipo": "New IPO Announcement",
    "ipo_opening": "IPO Opening Today",
    "ipo_closing_reminder": "IPO Closing Reminder",
    "subscription_update": "Subscription Update",
    "allotment_announcement": "Allotment Announcement",
    "listing_announcement": "Listing Announcement",
    "provider_failure": "Data Provider Failure Alert",
}


def send_telegram_alert(
    db: Session,
    event_type: str,
    message_body: str,
    http_client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    """
    Send an optional Telegram Bot notification if configured in .env and enabled in settings.
    Application works identically without Telegram tokens.
    """
    settings = get_settings()
    token = settings.telegram_bot_token.strip()
    chat_id = settings.telegram_chat_id.strip()

    user_pref = db.scalar(select(UserSetting).limit(1))
    enabled = bool(user_pref.telegram_notifications_enabled) if user_pref else False

    if not token or not chat_id:
        return {
            "configured": False,
            "enabled": enabled,
            "sent": False,
            "reason": "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured in .env (optional).",
        }

    if not enabled:
        return {
            "configured": True,
            "enabled": False,
            "sent": False,
            "reason": "Telegram notifications are disabled in User Settings.",
        }

    title = SUPPORTED_EVENTS.get(event_type, "IPO Intelligence Alert")
    text = (
        f"[IPO Intelligence — Paper Trading Research]\n"
        f"{title}\n"
        f"{message_body}\n"
        f"Time: {now_ist().strftime('%d %b %Y %I:%M %p IST')}"
    )
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {"chat_id": chat_id, "text": text}

    try:
        if http_client is not None:
            resp = http_client.post(url, json=payload, timeout=10.0)
        else:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(url, json=payload)

        if resp.status_code == 200:
            return {"configured": True, "enabled": True, "sent": True, "reason": "Delivered"}
        return {
            "configured": True,
            "enabled": True,
            "sent": False,
            "reason": f"Telegram API returned HTTP {resp.status_code}",
        }
    except Exception as exc:
        return {
            "configured": True,
            "enabled": True,
            "sent": False,
            "reason": f"Telegram delivery error: {type(exc).__name__}",
        }
