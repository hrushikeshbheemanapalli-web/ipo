"""Idempotent seed data for Phase 1: default settings, virtual portfolio, and 6 labeled DEMO IPOs."""

from datetime import date, datetime
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    IPO,
    IPOAnalysisScore,
    IPOFinancial,
    ListingPrice,
    PaperPortfolio,
    SubscriptionSnapshot,
    UserSetting,
)
from app.utils.formatting import IST, now_ist
from app.utils.identifiers import build_stable_key


DEMO_HISTORICAL_IPOS = [
    {
        "company_name": "Tata Technologies Ltd",
        "nse_symbol": "TATATECH",
        "bse_symbol": "544028",
        "isin": "INE142M01025",
        "exchange": "NSE & BSE",
        "board_type": "MAINBOARD",
        "industry": "Engineering R&D Services",
        "opening_date": date(2023, 11, 22),
        "closing_date": date(2023, 11, 24),
        "allotment_date": date(2023, 11, 28),
        "listing_date": date(2023, 11, 30),
        "price_band_min": 475.0,
        "price_band_max": 500.0,
        "issue_price": 500.0,
        "lot_size": 30,
        "issue_size_cr": 3042.51,
        "fresh_issue_cr": 0.0,
        "ofs_amount_cr": 3042.51,
        "registrar": "Link Intime India Pvt Ltd",
        "status": "LISTED",
        "sub": {"retail": 16.50, "nii": 62.11, "qib": 203.41, "total": 69.43},
        "listing": {"open": 1200.0, "close": 1313.0},
    },
    {
        "company_name": "Indian Renewable Energy Development Agency Ltd (IREDA)",
        "nse_symbol": "IREDA",
        "bse_symbol": "544026",
        "isin": "INE202E01016",
        "exchange": "NSE & BSE",
        "board_type": "MAINBOARD",
        "industry": "Renewable Energy Financing",
        "opening_date": date(2023, 11, 21),
        "closing_date": date(2023, 11, 23),
        "allotment_date": date(2023, 11, 27),
        "listing_date": date(2023, 11, 29),
        "price_band_min": 30.0,
        "price_band_max": 32.0,
        "issue_price": 32.0,
        "lot_size": 460,
        "issue_size_cr": 2150.21,
        "fresh_issue_cr": 1290.13,
        "ofs_amount_cr": 860.08,
        "registrar": "Link Intime India Pvt Ltd",
        "status": "LISTED",
        "sub": {"retail": 7.73, "nii": 24.16, "qib": 104.57, "total": 38.80},
        "listing": {"open": 50.0, "close": 60.0},
    },
    {
        "company_name": "Jyoti CNC Automation Ltd",
        "nse_symbol": "JYOTICNC",
        "bse_symbol": "544083",
        "isin": "INE980O01024",
        "exchange": "NSE & BSE",
        "board_type": "MAINBOARD",
        "industry": "CNC Machines & Industrial Automation",
        "opening_date": date(2024, 1, 9),
        "closing_date": date(2024, 1, 11),
        "allotment_date": date(2024, 1, 12),
        "listing_date": date(2024, 1, 16),
        "price_band_min": 315.0,
        "price_band_max": 331.0,
        "issue_price": 331.0,
        "lot_size": 45,
        "issue_size_cr": 1000.0,
        "fresh_issue_cr": 1000.0,
        "ofs_amount_cr": 0.0,
        "registrar": "Link Intime India Pvt Ltd",
        "status": "LISTED",
        "sub": {"retail": 26.17, "nii": 36.48, "qib": 44.13, "total": 38.53},
        "listing": {"open": 370.0, "close": 432.85},
    },
    {
        "company_name": "Bharti Hexacom Ltd",
        "nse_symbol": "BHARTIHEXA",
        "bse_symbol": "544162",
        "isin": "INE343G01021",
        "exchange": "NSE & BSE",
        "board_type": "MAINBOARD",
        "industry": "Telecom Services",
        "opening_date": date(2024, 4, 3),
        "closing_date": date(2024, 4, 5),
        "allotment_date": date(2024, 4, 8),
        "listing_date": date(2024, 4, 12),
        "price_band_min": 542.0,
        "price_band_max": 570.0,
        "issue_price": 570.0,
        "lot_size": 26,
        "issue_size_cr": 4275.0,
        "fresh_issue_cr": 0.0,
        "ofs_amount_cr": 4275.0,
        "registrar": "KFin Technologies Ltd",
        "status": "LISTED",
        "sub": {"retail": 2.83, "nii": 10.52, "qib": 48.57, "total": 29.88},
        "listing": {"open": 755.20, "close": 813.95},
    },
    {
        "company_name": "KRN Heat Exchanger and Refrigeration Ltd",
        "nse_symbol": "KRN",
        "bse_symbol": "544263",
        "isin": "INE0Q3J01015",
        "exchange": "NSE & BSE",
        "board_type": "MAINBOARD",
        "industry": "HVAC & Heat Exchangers",
        "opening_date": date(2024, 9, 25),
        "closing_date": date(2024, 9, 27),
        "allotment_date": date(2024, 9, 30),
        "listing_date": date(2024, 10, 3),
        "price_band_min": 209.0,
        "price_band_max": 220.0,
        "issue_price": 220.0,
        "lot_size": 65,
        "issue_size_cr": 341.95,
        "fresh_issue_cr": 341.95,
        "ofs_amount_cr": 0.0,
        "registrar": "Bigshare Services Pvt Ltd",
        "status": "LISTED",
        "sub": {"retail": 96.74, "nii": 431.63, "qib": 253.04, "total": 214.42},
        "listing": {"open": 480.0, "close": 478.0},
    },
    {
        "company_name": "Kay Cee Energy & Infra Ltd",
        "nse_symbol": "KCEIL",
        "bse_symbol": None,
        "isin": "INE0RCG01017",
        "exchange": "NSE",
        "board_type": "SME",
        "industry": "Power Transmission EPC",
        "opening_date": date(2023, 12, 28),
        "closing_date": date(2024, 1, 2),
        "allotment_date": date(2024, 1, 3),
        "listing_date": date(2024, 1, 5),
        "price_band_min": 51.0,
        "price_band_max": 54.0,
        "issue_price": 54.0,
        "lot_size": 2000,
        "issue_size_cr": 15.93,
        "fresh_issue_cr": 15.93,
        "ofs_amount_cr": 0.0,
        "registrar": "Bigshare Services Pvt Ltd",
        "status": "LISTED",
        "sub": {"retail": 1311.10, "nii": 1668.97, "qib": 127.71, "total": 1052.45},
        "listing": {"open": 252.0, "close": 264.60},
    },
]


def seed_initial_data(db: Session) -> None:
    """
    Create default user settings and virtual portfolio if absent,
    and remove any legacy demo IPO records so only original IPOs remain.
    """
    app_settings = get_settings()

    # 1. Default UserSetting
    setting = db.scalar(select(UserSetting).limit(1))
    if setting is None:
        setting = UserSetting(
            virtual_capital=app_settings.default_virtual_capital,
            weight_financial_strength=30.0,
            weight_valuation=25.0,
            weight_growth=20.0,
            weight_governance=15.0,
            weight_market_demand=10.0,
            theme="dark",
            telegram_notifications_enabled=False,
        )
        db.add(setting)

    # 2. Default PaperPortfolio (₹5,000 default virtual capital)
    portfolio = db.scalar(select(PaperPortfolio).limit(1))
    if portfolio is None:
        portfolio = PaperPortfolio(
            initial_virtual_capital=app_settings.default_virtual_capital,
            available_capital=app_settings.default_virtual_capital,
            allocated_capital=0.0,
            realized_pnl=0.0,
            unrealized_pnl=0.0,
        )
        db.add(portfolio)

    # 3. Remove any demo IPO records so production keeps only original IPOs
    demo_ipos = list(db.scalars(select(IPO).where(IPO.is_demo.is_(True))))
    for demo_ipo in demo_ipos:
        db.delete(demo_ipo)

    db.commit()


def seed_sample_test_ipos(db: Session) -> None:
    """Seed labeled sample historical IPOs strictly for isolated automated tests."""
    seed_initial_data(db)
    now = now_ist()
    for item in DEMO_HISTORICAL_IPOS:
        stable_key = build_stable_key(
            company_name=item["company_name"],
            isin=item["isin"],
            nse_symbol=item["nse_symbol"],
            bse_symbol=item["bse_symbol"],
            opening_date=item["opening_date"],
        )
        existing = db.scalar(select(IPO).where(IPO.stable_key == stable_key))
        if existing is not None:
            continue

        issue_price = item["issue_price"]
        lot_size = item["lot_size"]
        min_app_amt = round(issue_price * lot_size, 2) if issue_price and lot_size else None

        ipo = IPO(
            stable_key=stable_key,
            company_name=item["company_name"],
            nse_symbol=item["nse_symbol"],
            bse_symbol=item["bse_symbol"],
            isin=item["isin"],
            exchange=item["exchange"],
            board_type=item["board_type"],
            industry=item["industry"],
            opening_date=item["opening_date"],
            closing_date=item["closing_date"],
            allotment_date=item["allotment_date"],
            listing_date=item["listing_date"],
            price_band_min=item["price_band_min"],
            price_band_max=item["price_band_max"],
            issue_price=issue_price,
            lot_size=lot_size,
            min_application_amount=min_app_amt,
            issue_size_cr=item["issue_size_cr"],
            fresh_issue_cr=item["fresh_issue_cr"],
            ofs_amount_cr=item["ofs_amount_cr"],
            registrar=item["registrar"],
            drhp_url=None,
            rhp_url=None,
            status=item["status"],
            is_demo=True,
            data_source="Demo Historical Sample (Not Live)",
            source_freshness="demo",
            retrieved_at=now,
        )
        db.add(ipo)
        db.flush()

        # Subscription snapshot (labeled demo)
        sub_data = item["sub"]
        snap_dt = datetime.combine(item["closing_date"], datetime.min.time(), tzinfo=IST).replace(hour=17, minute=0)
        db.add(
            SubscriptionSnapshot(
                ipo_id=ipo.id,
                retail_sub=sub_data["retail"],
                nii_sub=sub_data["nii"],
                qib_sub=sub_data["qib"],
                total_sub=sub_data["total"],
                freshness_status="demo",
                source_name="Demo Historical Sample (Not Live)",
                snapshot_at=snap_dt,
            )
        )

        # Listing price with exact required formula: ((Listing - Issue) / Issue) * 100
        listing_data = item["listing"]
        gain_pct = round(((listing_data["open"] - issue_price) / issue_price) * 100.0, 2)
        db.add(
            ListingPrice(
                ipo_id=ipo.id,
                issue_price=issue_price,
                listing_open_price=listing_data["open"],
                first_day_close_price=listing_data["close"],
                listing_gain_pct=gain_pct,
                source_name="Demo Historical Sample (Not Live)",
                freshness_status="demo",
                retrieved_at=now,
            )
        )

        # Placeholder unavailable fundamental metrics (honestly marked unavailable until Phase 3 / user entry)
        db.add(
            IPOFinancial(
                ipo_id=ipo.id,
                metric_key="fresh_issue_ratio",
                metric_label="Fresh Issue Share of Offer",
                metric_value=round((item["fresh_issue_cr"] / item["issue_size_cr"]) * 100.0, 2)
                if item["issue_size_cr"]
                else None,
                unit="%",
                financial_year="Offer Structure",
                source_document="Demo Historical Offer Summary",
                formula="(Fresh Issue Cr / Total Issue Size Cr) * 100",
                availability_status="available" if item["issue_size_cr"] else "unavailable",
            )
        )

        # Placeholder analysis record showing Phase 3 scoring awaits full RHP metrics
        db.add(
            IPOAnalysisScore(
                ipo_id=ipo.id,
                total_score=None,
                confidence_score=0.0,
                classification="Insufficient data",
                explanation="Demo historical record seeded in Phase 1. Full fundamental scoring activates in Phase 3.",
                is_demo=True,
            )
        )

    db.commit()
