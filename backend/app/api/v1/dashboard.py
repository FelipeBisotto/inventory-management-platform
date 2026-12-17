from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep, SettingsDep
from app.schemas.common import ErrorResponse
from app.schemas.dashboard import DashboardResponse
from app.services.dashboard_service import DashboardService
from app.services.period import resolve_period

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get(
    "",
    response_model=DashboardResponse,
    responses={422: {"model": ErrorResponse, "description": "Invalid period"}},
)
def get_dashboard(
    session: SessionDep,
    settings: SettingsDep,
    start: Annotated[date | None, Query(description="First day (inclusive)")] = None,
    end: Annotated[date | None, Query(description="Last day (inclusive)")] = None,
) -> DashboardResponse:
    """KPIs, monthly sales, most moved products and current stock for a period.

    Without a period, the last 12 months are used (BR-18).
    """
    period = resolve_period(
        start, end, tz=settings.business_timezone, default_days=settings.default_period_days
    )
    return DashboardService(session, settings).build(period)
