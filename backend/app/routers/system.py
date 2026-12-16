"""System health and data-source registry endpoints."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import desc, select, text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import DataProviderLog
from app.schemas.system import DataSourceStatus, HealthResponse
from app.utils.formatting import now_ist

router = APIRouter(prefix="/api/system", tags=["System"])

FREE_DATA_SOURCES = [
    {
        "name": "Rahul Gokhale IPO API",
        "category": "Free Community API",
        "url": "https://rahulgokhale.in/api/v1/ipos/latest.json",
        "notes": "Daily cached JSON IPO calendar with SEBI filing links.",
    },
    {
        "name": "IPOs.Markets Subscription API",
        "category": "Free Subscription API",
        "url": "https://ipos.markets/api/v1/subscription",
        "notes": "Free category-wise subscription API (NSE/BSE mirror).",
    },
    {
        "name": "SEBI Offer Documents",
        "category": "Regulator",
        "url": "https://www.sebi.gov.in/",
        "notes": "Authoritative DRHP/RHP filings source.",
    },
    {
        "name": "NSE India IPO Calendar",
        "category": "Official Exchange",
        "url": "https://www.nseindia.com/market-data/all-upcoming-issues-ipo",
        "notes": "Polite check only (no anti-bot bypass; CSV/JSON fallback supported).",
    },
    {
        "name": "BSE India Public Issues",
        "category": "Official Exchange",
        "url": "https://www.bseindia.com/markets/PublicIssues/IPOIssues_new.aspx?id=1&Type=p",
        "notes": "Polite check only (no 403 bypass; CSV/JSON fallback supported).",
    },
]


def get_data_source_statuses(db: Session) -> List[DataSourceStatus]:
    """Return status of all configured free data sources from provider logs."""
    statuses: List[DataSourceStatus] = []
    for src in FREE_DATA_SOURCES:
        latest_log = db.scalar(
            select(DataProviderLog)
            .where(DataProviderLog.provider_name == src["name"])
            .order_by(desc(DataProviderLog.checked_at), desc(DataProviderLog.id))
            .limit(1)
        )
        if latest_log is None:
            statuses.append(
                DataSourceStatus(
                    name=src["name"],
                    category=src["category"],
                    url=src["url"],
                    status="not_synced",
                    last_checked_at=None,
                    notes=src["notes"],
                )
            )
        else:
            if latest_log.status in ("SUCCESS", "CACHED"):
                mapped_status = "healthy" if latest_log.status == "SUCCESS" else "cached"
                note = f"{latest_log.records_fetched} record(s) • {latest_log.latency_ms or 0} ms"
            elif latest_log.status in ("BLOCKED", "TIMEOUT"):
                mapped_status = latest_log.status.lower()
                note = latest_log.error_message or src["notes"]
            else:
                mapped_status = "degraded"
                note = latest_log.error_message or src["notes"]
            statuses.append(
                DataSourceStatus(
                    name=src["name"],
                    category=src["category"],
                    url=src["url"],
                    status=mapped_status,
                    last_checked_at=latest_log.checked_at,
                    notes=note,
                )
            )
    return statuses


@router.get("/health", response_model=HealthResponse)
def system_health(db: Session = Depends(get_db)) -> HealthResponse:
    """Verify backend health, SQLite connectivity, IST clock, and Paper Trading guard."""
    settings = get_settings()
    db_ok = False
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        app_name=settings.app_name,
        version=settings.app_version,
        paper_trading_only=True,
        timezone=settings.timezone,
        server_time_ist=now_ist(),
        database_connected=db_ok,
        gemini_configured=bool(settings.gemini_api_key.strip()),
        telegram_configured=bool(settings.telegram_bot_token.strip() and settings.telegram_chat_id.strip()),
    )


@router.get("/data-sources", response_model=List[DataSourceStatus])
def list_data_sources(db: Session = Depends(get_db)) -> List[DataSourceStatus]:
    """List free IPO data providers and their latest health status."""
    return get_data_source_statuses(db)
