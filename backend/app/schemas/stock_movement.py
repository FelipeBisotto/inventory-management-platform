from datetime import datetime

from app.models.stock_movement import MovementType
from app.schemas.common import ApiModel, Money, PositiveInt


class StockMovementCreate(ApiModel):
    product_id: PositiveInt
    type: MovementType
    # BR-11: quantity is a whole number greater than zero.
    quantity: PositiveInt


class StockMovementRead(ApiModel):
    id: int
    product_id: int
    product_name: str
    type: MovementType
    quantity: int
    unit_price: Money
    total_value: Money
    occurred_at: datetime
