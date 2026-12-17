from datetime import date
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.repositories.analytics_repository import AnalyticsRepository, MonthlySalesRow
from app.schemas.common import Period
from app.schemas.dashboard import (
    DashboardKpis,
    DashboardResponse,
    MonthlySales,
    StockPosition,
    TopProduct,
)
from app.services.period import to_datetime_range


def _months_between(start: date, end: date) -> list[date]:
    months, current = [], start.replace(day=1)
    while current <= end:
        months.append(current)
        current = current.replace(
            year=current.year + current.month // 12, month=current.month % 12 + 1
        )
    return months


def fill_missing_months(rows: list[MonthlySalesRow], period: Period) -> list[MonthlySales]:
    """BR-23: months without sales appear with zero, so the chart has no gaps."""
    by_month = {row.month: row for row in rows}
    result = []
    for month in _months_between(period.start, period.end):
        row = by_month.get(month)
        result.append(
            MonthlySales(
                month=month,
                revenue=row.revenue if row else Decimal("0"),
                items_sold=row.items_sold if row else 0,
            )
        )
    return result


class DashboardService:
    def __init__(self, session: Session, settings: Settings) -> None:
        self.analytics = AnalyticsRepository(session)
        self.settings = settings

    def build(self, period: Period) -> DashboardResponse:
        tz = self.settings.business_timezone
        start, end = to_datetime_range(period, tz)

        stock_totals = self.analytics.stock_totals()
        sales = self.analytics.sales_totals(start, end)

        return DashboardResponse(
            period=period,
            currency=self.settings.currency,
            kpis=DashboardKpis(
                stock_value=stock_totals.stock_value,
                items_in_stock=stock_totals.items_in_stock,
                revenue=sales.revenue,
                items_sold=sales.items_sold,
                movements=self.analytics.movement_count(start, end),
            ),
            monthly_sales=fill_missing_months(self.analytics.monthly_sales(start, end, tz), period),
            top_products=[
                TopProduct(**row._asdict())
                for row in self.analytics.top_products(start, end, self.settings.top_products_limit)
            ],
            stock=[
                StockPosition(
                    product_id=p.id,
                    name=p.name,
                    category=p.category,
                    quantity=p.quantity,
                    unit_price=p.unit_price,
                    stock_value=p.stock_value,
                )
                for p in self.analytics.stock_positions()
            ],
        )
