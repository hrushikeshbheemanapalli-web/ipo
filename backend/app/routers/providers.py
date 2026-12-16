"""Provider sync, health logs, and manual CSV/JSON fallback import endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import DataProviderLog
from app.services.ingestion import import_manual_records, refresh_all_providers

router = APIRouter(prefix="/api/providers", tags=["Providers"])


class ManualImportTextRequest(BaseModel):
    format: str  # "csv" or "json"
    content: str


@router.post("/sync")
def sync_providers(
    force_refresh: bool = Query(default=False),
    provider: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> dict:
    """Trigger safe refresh from free IPO data providers with caching and attribution."""
    return refresh_all_providers(db, force_refresh=force_refresh, provider_filter=provider)


@router.get("/logs")
def get_provider_logs(
    limit: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[dict]:
    """Return recent data provider execution and error logs."""
    rows = list(
        db.scalars(
            select(DataProviderLog).order_by(desc(DataProviderLog.checked_at), desc(DataProviderLog.id)).limit(limit)
        )
    )
    return [
        {
            "id": row.id,
            "provider_name": row.provider_name,
            "endpoint": row.endpoint,
            "status": row.status,
            "http_status": row.http_status,
            "records_fetched": row.records_fetched,
            "latency_ms": row.latency_ms,
            "error_message": row.error_message,
            "checked_at": row.checked_at.isoformat(),
        }
        for row in rows
    ]


@router.post("/import")
async def import_ipo_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> dict:
    """Upload a CSV or JSON file of IPO records when live providers are unavailable."""
    filename = (file.filename or "").lower()
    if filename.endswith(".csv"):
        fmt = "csv"
    elif filename.endswith(".json"):
        fmt = "json"
    else:
        raise HTTPException(status_code=400, detail="Only .csv or .json files are supported.")

    raw_bytes = await file.read()
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise HTTPException(status_code=400, detail="File must be UTF-8 encoded.") from exc

    try:
        return import_manual_records(db, raw_content=text, file_format=fmt)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/import-text")
def import_ipo_text(
    payload: ManualImportTextRequest,
    db: Session = Depends(get_db),
) -> dict:
    """Import raw CSV or JSON text directly."""
    try:
        return import_manual_records(db, raw_content=payload.content, file_format=payload.format)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
