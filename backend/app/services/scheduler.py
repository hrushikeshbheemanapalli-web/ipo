"""APScheduler background data refresh respecting free API polling limits."""

import logging
from typing import Optional

from apscheduler.schedulers.background import BackgroundScheduler

from app.database import SessionLocal
from app.services.ingestion import refresh_all_providers

logger = logging.getLogger(__name__)

_scheduler: Optional[BackgroundScheduler] = None


def _scheduled_refresh_job() -> None:
    try:
        with SessionLocal() as db:
            refresh_all_providers(db, force_refresh=False)
    except Exception as exc:
        logger.warning("Scheduled provider refresh failed: %s", exc)


def start_scheduler() -> None:
    """Start APScheduler with a 6-hour interval (respecting daily-updated sources)."""
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        return
    _scheduler = BackgroundScheduler(timezone="Asia/Kolkata")
    _scheduler.add_job(
        _scheduled_refresh_job,
        trigger="interval",
        hours=6,
        id="free_ipo_provider_refresh",
        replace_existing=True,
    )
    _scheduler.start()


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler is not None and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None
