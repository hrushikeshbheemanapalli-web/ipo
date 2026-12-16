"""Paper Trading, Allotments, Portfolio, Listing Prices, and Historical Performance ORM models."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.formatting import now_ist


class PaperApplication(Base):
    """Virtual IPO application (strictly paper trading only)."""

    __tablename__ = "paper_applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(24), nullable=False, default="RETAIL")
    lots_applied: Mapped[int] = mapped_column(Integer, nullable=False)
    shares_applied: Mapped[int] = mapped_column(Integer, nullable=False)
    bid_price: Mapped[float] = mapped_column(Float, nullable=False)
    amount_blocked: Mapped[float] = mapped_column(Float, nullable=False)
    application_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUBMITTED", index=True)
    simulation_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="MANUAL")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)

    allotment: Mapped[Optional["PaperAllotment"]] = relationship(
        back_populates="application", uselist=False, cascade="all, delete-orphan"
    )


class PaperAllotment(Base):
    """Paper allotment record supporting Manual, Historical Replay, and Hypothetical Simulation modes."""

    __tablename__ = "paper_allotments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(
        ForeignKey("paper_applications.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    mode: Mapped[str] = mapped_column(String(32), nullable=False)
    allotment_status: Mapped[str] = mapped_column(String(32), nullable=False)
    allotted_shares: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    allotted_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    refund_amount: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    assumed_probability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    disclosure_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    allotted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)

    application: Mapped["PaperApplication"] = relationship(back_populates="allotment")


class PaperPortfolio(Base):
    """Virtual capital and simulated P&L state."""

    __tablename__ = "paper_portfolio"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    initial_virtual_capital: Mapped[float] = mapped_column(Float, nullable=False, default=5000.0)
    available_capital: Mapped[float] = mapped_column(Float, nullable=False, default=5000.0)
    allocated_capital: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    realized_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unrealized_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_ist, onupdate=now_ist
    )


class ListingPrice(Base):
    """Post-listing price milestones and listing gain %."""

    __tablename__ = "listing_prices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(
        ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    issue_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    listing_open_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    first_day_close_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    one_week_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    one_month_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    three_month_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    listing_gain_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    source_name: Mapped[str] = mapped_column(String(100), nullable=False, default="Unavailable")
    freshness_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unavailable")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)

    ipo = relationship("IPO", back_populates="listing_price")


class HistoricalPerformance(Base):
    """Historical virtual portfolio and exited paper trade performance snapshots."""

    __tablename__ = "historical_performance"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("paper_applications.id", ondelete="SET NULL"), nullable=True, index=True
    )
    ipo_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("ipos.id", ondelete="SET NULL"), nullable=True, index=True
    )
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    portfolio_value: Mapped[float] = mapped_column(Float, nullable=False)
    gross_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_net_pnl: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    exit_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cost_disclosure: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
