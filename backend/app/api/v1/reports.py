from datetime import date, datetime
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Query, Response

from app.api.deps import SessionDep, SettingsDep
from app.exporters.csv_exporter import movements_to_csv, stock_to_csv
from app.exporters.pdf_exporter import stock_to_pdf
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.stock_movement_repository import StockMovementRepository
from app.schemas.dashboard import StockPosition
from app.schemas.report import ReportFormat
from app.schemas.stock_movement import StockMovementRead
from app.services.period import resolve_period, to_datetime_range

router = APIRouter(prefix="/reports", tags=["Reports"])


def _attachment(content: str | bytes, media_type: str, filename: str) -> Response:
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/stock",
    response_model=list[StockPosition],
    responses={200: {"content": {"text/csv": {}, "application/pdf": {}}}},
)
def stock_report(
    session: SessionDep,
    settings: SettingsDep,
    format: ReportFormat = ReportFormat.JSON,
) -> Response | list[StockPosition]:
    """Current stock position of every product, as JSON, CSV or PDF."""
    products = AnalyticsRepository(session).stock_positions()
    now = datetime.now(ZoneInfo(settings.business_timezone))
    stamp = now.strftime("%Y%m%d")

    if format is ReportFormat.CSV:
        return _attachment(stock_to_csv(products), "text/csv", f"stock-{stamp}.csv")
    if format is ReportFormat.PDF:
        pdf = stock_to_pdf(products, currency=settings.currency, generated_at=now)
        return _attachment(pdf, "application/pdf", f"stock-{stamp}.pdf")
    return [
        StockPosition(
            product_id=p.id,
            name=p.name,
            category=p.category,
            quantity=p.quantity,
            unit_price=p.unit_price,
            stock_value=p.stock_value,
        )
        for p in products
    ]


@router.get(
    "/movements",
    response_model=list[StockMovementRead],
    responses={200: {"content": {"text/csv": {}}}},
)
def movements_report(
    session: SessionDep,
    settings: SettingsDep,
    start: Annotated[date | None, Query(description="First day (inclusive)")] = None,
    end: Annotated[date | None, Query(description="Last day (inclusive)")] = None,
    format: Annotated[ReportFormat, Query(description="json or csv")] = ReportFormat.JSON,
) -> Response | list[StockMovementRead]:
    """Every movement in a period (default: last 12 months), oldest first."""
    period = resolve_period(
        start, end, tz=settings.business_timezone, default_days=settings.default_period_days
    )
    movements = StockMovementRepository(session).list_in_period(
        *to_datetime_range(period, settings.business_timezone)
    )
    if format is ReportFormat.CSV:
        filename = f"movements-{period.start:%Y%m%d}-{period.end:%Y%m%d}.csv"
        return _attachment(movements_to_csv(movements), "text/csv", filename)
    return [StockMovementRead.model_validate(m) for m in movements]
