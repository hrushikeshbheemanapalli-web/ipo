"""User settings endpoints (virtual capital, scoring weights, theme)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import PaperPortfolio, UserSetting
from app.schemas.system import UserSettingsResponse, UserSettingsUpdate

router = APIRouter(prefix="/api/settings", tags=["Settings"])


@router.get("", response_model=UserSettingsResponse)
def get_user_settings(db: Session = Depends(get_db)) -> UserSettingsResponse:
    setting = db.scalar(select(UserSetting).limit(1))
    if setting is None:
        raise HTTPException(status_code=404, detail="User settings not initialized")
    return UserSettingsResponse.model_validate(setting)


@router.patch("", response_model=UserSettingsResponse)
def update_user_settings(payload: UserSettingsUpdate, db: Session = Depends(get_db)) -> UserSettingsResponse:
    setting = db.scalar(select(UserSetting).limit(1))
    if setting is None:
        raise HTTPException(status_code=404, detail="User settings not initialized")

    updates = payload.model_dump(exclude_unset=True)

    # Validate scoring weights sum to 100 if any weight is updated
    weight_keys = [
        "weight_financial_strength",
        "weight_valuation",
        "weight_growth",
        "weight_governance",
        "weight_market_demand",
    ]
    if any(k in updates for k in weight_keys):
        projected_sum = sum(
            updates.get(k, getattr(setting, k)) for k in weight_keys
        )
        if abs(projected_sum - 100.0) > 0.01:
            raise HTTPException(
                status_code=422,
                detail=f"Scoring weights must sum to 100.0 (got {projected_sum:.2f})",
            )

    # Sync virtual capital adjustment into paper_portfolio available capital cleanly
    if "virtual_capital" in updates:
        new_cap = updates["virtual_capital"]
        portfolio = db.scalar(select(PaperPortfolio).limit(1))
        if portfolio is not None:
            if new_cap < portfolio.allocated_capital:
                raise HTTPException(
                    status_code=422,
                    detail="Virtual capital cannot be reduced below currently allocated capital.",
                )
            delta = new_cap - portfolio.initial_virtual_capital
            portfolio.initial_virtual_capital = new_cap
            portfolio.available_capital = round(portfolio.available_capital + delta, 2)

    for key, val in updates.items():
        setattr(setting, key, val)

    db.commit()
    db.refresh(setting)
    return UserSettingsResponse.model_validate(setting)
