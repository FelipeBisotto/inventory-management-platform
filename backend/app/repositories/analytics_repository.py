"""Read-only aggregate queries used by the dashboard, reports and the assistant."""

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import NamedTuple

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models import MovementType, Product, StockMovement


class SalesTotals(NamedTuple):
    revenue: Decimal
    items_sold: int


class MonthlySalesRow(NamedTuple):
    month: date
    revenue: Decimal
    items_sold: int


class TopProductRow(NamedTuple):
    product_id: int
    name: str
    movement_count: int
    inbound_quantity: int
    outbound_quantity: int


class StockTotals(NamedTuple):
    stock_value: Decimal
    items_in_stock: int


_is_outbound = StockMovement.type == MovementType.OUTBOUND
_revenue = func.coalesce(func.sum(StockMovement.quantity * StockMovement.unit_price), 0)
_items = func.coalesce(func.sum(StockMovement.quantity), 0)


class AnalyticsRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def stock_totals(self) -> StockTotals:
        """BR-21: stock value is computed in real time from current quantity x current price."""
        row = self.session.execute(
            select(
                func.coalesce(func.sum(Product.quantity * Product.unit_price), 0),
                func.coalesce(func.sum(Product.quantity), 0),
            )
        ).one()
        return StockTotals(Decimal(row[0]), int(row[1]))

    def stock_positions(self) -> Sequence[Product]:
        return self.session.scalars(select(Product).order_by(func.lower(Product.name))).all()

    def sales_totals(self, start: datetime, end: datetime) -> SalesTotals:
        """BR-20: a sale is an outbound movement, valued at the price snapshot of the movement."""
        row = self.session.execute(
            select(_revenue, _items).where(
                _is_outbound,
                StockMovement.occurred_at >= start,
                StockMovement.occurred_at < end,
            )
        ).one()
        return SalesTotals(Decimal(row[0]), int(row[1]))

    def movement_count(self, start: datetime, end: datetime) -> int:
        stmt = select(func.count(StockMovement.id)).where(
            StockMovement.occurred_at >= start, StockMovement.occurred_at < end
        )
        return int(self.session.scalar(stmt) or 0)

    def monthly_sales(self, start: datetime, end: datetime, tz: str) -> list[MonthlySalesRow]:
        """Outbound revenue grouped by calendar month in the business time zone (BR-23)."""
        month = func.date_trunc("month", func.timezone(tz, StockMovement.occurred_at)).label("m")
        rows = self.session.execute(
            select(month, _revenue, _items)
            .where(
                _is_outbound,
                StockMovement.occurred_at >= start,
                StockMovement.occurred_at < end,
            )
            .group_by(month)
            .order_by(month)
        ).all()
        return [MonthlySalesRow(r[0].date(), Decimal(r[1]), int(r[2])) for r in rows]

    def top_products(self, start: datetime, end: datetime, limit: int) -> list[TopProductRow]:
        """Products ranked by number of movements (inbound + outbound) inside the period (BR-22)."""
        movement_count = func.count(StockMovement.id)
        inbound = func.coalesce(
            func.sum(case((StockMovement.type == MovementType.INBOUND, StockMovement.quantity))), 0
        )
        outbound = func.coalesce(func.sum(case((_is_outbound, StockMovement.quantity))), 0)
        rows = self.session.execute(
            select(Product.id, Product.name, movement_count, inbound, outbound)
            .join(StockMovement, StockMovement.product_id == Product.id)
            .where(StockMovement.occurred_at >= start, StockMovement.occurred_at < end)
            .group_by(Product.id, Product.name)
            .order_by(movement_count.desc(), func.lower(Product.name))
            .limit(limit)
        ).all()
        return [TopProductRow(r[0], r[1], int(r[2]), int(r[3]), int(r[4])) for r in rows]
