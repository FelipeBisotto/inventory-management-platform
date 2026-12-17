from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models import MovementType, Product, StockMovement

TZ = ZoneInfo("America/Sao_Paulo")


def add_movement(
    session: Session,
    product: Product,
    movement_type: MovementType,
    quantity: int,
    occurred_at: datetime,
    unit_price: Decimal | None = None,
) -> StockMovement:
    """Inserts a historical movement directly (the API always stamps the current time)."""
    movement = StockMovement(
        product_id=product.id,
        type=movement_type,
        quantity=quantity,
        unit_price=unit_price or product.unit_price,
        occurred_at=occurred_at,
    )
    session.add(movement)
    session.flush()
    return movement
