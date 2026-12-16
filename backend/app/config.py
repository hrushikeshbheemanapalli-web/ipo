"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DB_PATH = (PROJECT_ROOT / "data" / "ipo_intelligence.db").resolve()


class Settings(BaseSettings):
    """Runtime settings with safe local defaults and optional integrations."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "IPO Intelligence"
    app_version: str = "0.1.0-phase1"
    paper_trading_only: bool = True
    timezone: str = "Asia/Kolkata"
    default_virtual_capital: float = Field(default=5000.0, gt=0)

    database_url: str = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional integrations (Phase 6) — never required to run
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    gemini_api_key: str = ""

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
