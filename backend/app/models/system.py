"""System-level ORM models: DataProviderLog and UserSetting."""

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.utils.formatting import now_ist


class DataProviderLog(Base):
    """Audit log for external free IPO data provider requests and failures."""

    __tablename__ = "data_provider_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(500), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    records_fetched: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist, index=True)


class UserSetting(Base):
    """Non-sensitive user preferences for virtual capital, scoring weights, and UI theme."""

    __tablename__ = "user_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    virtual_capital: Mapped[float] = mapped_column(Float, nullable=False, default=5000.0)
    weight_financial_strength: Mapped[float] = mapped_column(Float, nullable=False, default=30.0)
    weight_valuation: Mapped[float] = mapped_column(Float, nullable=False, default=25.0)
    weight_growth: Mapped[float] = mapped_column(Float, nullable=False, default=20.0)
    weight_governance: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    weight_market_demand: Mapped[float] = mapped_column(Float, nullable=False, default=10.0)
    theme: Mapped[str] = mapped_column(String(16), nullable=False, default="dark")
    telegram_notifications_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_ist, onupdate=now_ist
    )
