from datetime import date, datetime

from app.models.stock_movement import MovementType
from app.schemas.common import ApiModel, Money, Period


class StockPosition(ApiModel):
    product_id: int
    name: str
    category: str
    quantity: int
    unit_price: Money
    stock_value: Money


class TopProduct(ApiModel):
    product_id: int
    name: str
    movement_count: int
    inbound_quantity: int
    outbound_quantity: int


class MonthlySales(ApiModel):
    month: date  # first day of the month
    revenue: Money
    items_sold: int


class MovementSummary(ApiModel):
    product_id: int
    product_name: str
    type: MovementType
    quantity: int
    unit_price: Money
    occurred_at: datetime


class DashboardKpis(ApiModel):
    stock_value: Money
    items_in_stock: int
    revenue: Money
    items_sold: int
    movements: int


class DashboardResponse(ApiModel):
    period: Period
    currency: str
    kpis: DashboardKpis
    monthly_sales: list[MonthlySales]
    top_products: list[TopProduct]
    stock: list[StockPosition]
