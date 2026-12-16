"""Pydantic schemas for dashboard summary, system health, data sources, and user settings."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class DataSourceStatus(BaseModel):
    name: str
    category: str
    url: str
    status: str  # "pending_phase_2" | "healthy" | "degraded" | "unavailable"
    last_checked_at: Optional[datetime] = None
    notes: str


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    paper_trading_only: bool
    timezone: str
    server_time_ist: datetime
    database_connected: bool
    gemini_configured: bool
    telegram_configured: bool


class PortfolioSnapshotSummary(BaseModel):
    initial_virtual_capital: float
    available_capital: float
    allocated_capital: float
    realized_pnl: float
    unrealized_pnl: float
    total_simulated_pnl: float
    portfolio_value: float


class DashboardSummaryResponse(BaseModel):
    paper_trading_only: bool = True
    server_time_ist: datetime
    total_ipos_tracked: int
    upcoming_ipos: int
    open_ipos: int
    closed_awaiting_allotment: int
    recently_listed_ipos: int
    demo_records_count: int
    live_records_count: int
    portfolio: PortfolioSnapshotSummary
    latest_subscriptions: List[dict]
    analysis_history: List[dict]
    data_sources: List[DataSourceStatus]


class UserSettingsResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    virtual_capital: float
    weight_financial_strength: float
    weight_valuation: float
    weight_growth: float
    weight_governance: float
    weight_market_demand: float
    theme: str
    telegram_notifications_enabled: bool
    updated_at: datetime


class UserSettingsUpdate(BaseModel):
    virtual_capital: Optional[float] = Field(default=None, ge=100.0, le=100000000.0)
    weight_financial_strength: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    weight_valuation: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    weight_growth: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    weight_governance: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    weight_market_demand: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    theme: Optional[str] = Field(default=None, pattern="^(dark|light)$")
    telegram_notifications_enabled: Optional[bool] = None
