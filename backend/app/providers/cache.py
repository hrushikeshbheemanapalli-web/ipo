"""Disk-backed response cache with TTL and rate-limit cooldown tracking."""

import hashlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional

from app.config import PROJECT_ROOT
from app.utils.formatting import IST, now_ist


class ResponseCache:
    """Simple JSON file cache under data/cache/ to respect free API rate limits."""

    def __init__(self, cache_dir: Optional[Path] = None) -> None:
        self.cache_dir = cache_dir or (PROJECT_ROOT / "data" / "cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _entry_path(self, key: str) -> Path:
        digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:24]
        return self.cache_dir / f"{digest}.json"

    def get(self, key: str, ttl_seconds: int) -> Optional[dict[str, Any]]:
        """Return cached payload envelope if present and within TTL, else None."""
        path = self._entry_path(key)
        if not path.exists():
            return None
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
            cached_at = datetime.fromisoformat(envelope["cached_at"])
            if cached_at.tzinfo is None:
                cached_at = cached_at.replace(tzinfo=IST)
            if now_ist() - cached_at <= timedelta(seconds=ttl_seconds):
                return envelope
        except (OSError, KeyError, ValueError, json.JSONDecodeError):
            return None
        return None

    def set(self, key: str, payload: Any, source_url: str) -> datetime:
        """Persist response payload with Asia/Kolkata timestamp."""
        cached_at = now_ist()
        envelope = {
            "source_url": source_url,
            "cached_at": cached_at.isoformat(),
            "payload": payload,
        }
        self._entry_path(key).write_text(json.dumps(envelope, ensure_ascii=False), encoding="utf-8")
        return cached_at
