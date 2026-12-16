"""Core IPO, Financials, Documents, Subscription, and Analysis Score ORM models."""

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.utils.formatting import now_ist


class IPO(Base):
    """Master IPO record with stable_key uniqueness to prevent duplicates."""

    __tablename__ = "ipos"
    __table_args__ = (
        Index("ix_ipos_status_board", "status", "board_type"),
        Index("ix_ipos_opening_date", "opening_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stable_key: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    nse_symbol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    bse_symbol: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    isin: Mapped[Optional[str]] = mapped_column(String(20), nullable=True, unique=True, index=True)
    exchange: Mapped[str] = mapped_column(String(32), nullable=False, default="NSE & BSE")
    board_type: Mapped[str] = mapped_column(String(20), nullable=False, default="MAINBOARD", index=True)
    industry: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    opening_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    closing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    allotment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    listing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    price_band_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    price_band_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    issue_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lot_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_application_amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    issue_size_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fresh_issue_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ofs_amount_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    registrar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    drhp_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    rhp_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    status: Mapped[str] = mapped_column(String(40), nullable=False, default="UPCOMING", index=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    data_source: Mapped[str] = mapped_column(String(100), nullable=False, default="Manual")
    source_freshness: Mapped[str] = mapped_column(String(32), nullable=False, default="unavailable")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_ist, onupdate=now_ist
    )

    financials: Mapped[List["IPOFinancial"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    documents: Mapped[List["IPODocument"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    subscriptions: Mapped[List["SubscriptionSnapshot"]] = relationship(
        back_populates="ipo", cascade="all, delete-orphan"
    )
    analysis_scores: Mapped[List["IPOAnalysisScore"]] = relationship(
        back_populates="ipo", cascade="all, delete-orphan"
    )
    listing_price: Mapped[Optional["ListingPrice"]] = relationship(
        back_populates="ipo", uselist=False, cascade="all, delete-orphan"
    )


class IPOFinancial(Base):
    """Per-metric fundamental analysis record with source & availability tracking."""

    __tablename__ = "ipo_financials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    metric_label: Mapped[str] = mapped_column(String(128), nullable=False)
    metric_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    text_value: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    financial_year: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    source_document: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    formula: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    availability_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unavailable")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=now_ist, onupdate=now_ist
    )

    ipo: Mapped["IPO"] = relationship(back_populates="financials")


class IPODocument(Base):
    """DRHP / RHP / Addendum document references and cache metadata."""

    __tablename__ = "ipo_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    doc_type: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    local_path: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    source_name: Mapped[str] = mapped_column(String(100), nullable=False, default="SEBI")
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)

    ipo: Mapped["IPO"] = relationship(back_populates="documents")


class SubscriptionSnapshot(Base):
    """Historical and latest IPO subscription snapshots."""

    __tablename__ = "subscription_snapshots"
    __table_args__ = (Index("ix_sub_ipo_time", "ipo_id", "snapshot_at"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    retail_sub: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nii_sub: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    qib_sub: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    employee_sub: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_sub: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    freshness_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unavailable")
    source_name: Mapped[str] = mapped_column(String(100), nullable=False, default="Unavailable")
    snapshot_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)

    ipo: Mapped["IPO"] = relationship(back_populates="subscriptions")


class IPOAnalysisScore(Base):
    """Explainable 0-100 research score record with confidence indicator."""

    __tablename__ = "ipo_analysis_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipo_id: Mapped[int] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    total_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    financial_strength_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    valuation_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    growth_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    governance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    market_demand_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    classification: Mapped[str] = mapped_column(String(64), nullable=False, default="Insufficient data")
    weights_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    positive_factors_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    negative_factors_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    missing_data_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_ist)

    ipo: Mapped["IPO"] = relationship(back_populates="analysis_scores")
