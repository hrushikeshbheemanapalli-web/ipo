"""FastAPI application entrypoint for IPO Intelligence (Paper Trading Only)."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import SessionLocal, init_db
from app.routers import (
    analysis,
    analytics,
    dashboard,
    ipos,
    notifications_ai,
    paper_trading,
    providers,
    settings as settings_router,
    subscriptions,
    system,
)
from app.services.scheduler import start_scheduler, stop_scheduler
from app.services.seed_demo import seed_initial_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite schema, seed initial records, and start safe scheduler."""
    init_db()
    with SessionLocal() as db:
        seed_initial_data(db)
    if getattr(_app.state, "enable_scheduler", True):
        start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


def create_app(enable_scheduler: bool = True) -> FastAPI:
    app_settings = get_settings()
    app = FastAPI(
        title="IPO Intelligence API",
        description=(
            "Indian IPO Research & Paper Trading Simulator. "
            "PAPER TRADING ONLY — educational and research use."
        ),
        version=app_settings.app_version,
        lifespan=lifespan,
    )
    app.state.enable_scheduler = enable_scheduler

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(system.router)
    app.include_router(dashboard.router)
    app.include_router(ipos.router)
    app.include_router(analysis.router)
    app.include_router(subscriptions.router)
    app.include_router(paper_trading.router)
    app.include_router(analytics.router)
    app.include_router(notifications_ai.router)
    app.include_router(providers.router)
    app.include_router(settings_router.router)

    @app.get("/", tags=["Root"])
    def root() -> dict:
        return {
            "app": app_settings.app_name,
            "version": app_settings.app_version,
            "paper_trading_only": True,
            "timezone": app_settings.timezone,
            "docs": "/docs",
        }

    return app


app = create_app()
