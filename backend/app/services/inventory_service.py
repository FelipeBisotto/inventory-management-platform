import logging
from collections.abc import Sequence
from datetime import datetime

from sqlalchemy.orm import Session

from app.core import metrics
from app.core.errors import InsufficientStockError, NotFoundError
from app.models import MovementType, StockMovement
from app.repositories.product_repository import ProductRepository
from app.repositories.stock_movement_repository import StockMovementRepository
from app.schemas.stock_movement import StockMovementCreate

logger = logging.getLogger(__name__)


class InventoryService:
    """Owns every change to stock levels. Stock is only modified through movements (BR-09)."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.products = ProductRepository(session)
        self.movements = StockMovementRepository(session)

    def register_movement(self, data: StockMovementCreate) -> StockMovement:
        # The row lock is held until commit, so the check and the update below are atomic.
        product = self.products.get_for_update(data.product_id)
        if product is None:
            # BR-10: a movement must reference an existing product.
            raise NotFoundError(f"Product {data.product_id} not found.")

        if data.type is MovementType.OUTBOUND:
            # BR-13: outbound movements cannot exceed the available stock.
            if data.quantity > product.quantity:
                metrics.rejected_outbound_movements.add(1)
                # Nothing was changed; the request-scoped session rolls back and releases the lock.
                raise InsufficientStockError(
                    f"Insufficient stock for '{product.name}': requested {data.quantity}, "
                    f"available {product.quantity}."
                )
            product.quantity -= data.quantity
        else:
            product.quantity += data.quantity

        # BR-14 / BR-16 / BR-17: stock update and ledger entry are committed in one transaction,
        # the timestamp is set by the database and the current price is snapshotted.
        movement = StockMovement(
            product=product,
            type=data.type,
            quantity=data.quantity,
            unit_price=product.unit_price,
        )
        self.movements.add(movement)
        self.session.commit()

        attributes = {"movement.type": data.type.value}
        metrics.stock_movements.add(1, attributes)
        metrics.stock_movement_units.add(data.quantity, attributes)
        logger.info(
            "stock movement registered",
            extra={
                "movement_id": movement.id,
                "product_id": product.id,
                "type": data.type.value,
                "quantity": data.quantity,
                "stock_after": product.quantity,
            },
        )
        return movement

    def list_movements(
        self,
        *,
        limit: int,
        offset: int,
        product_id: int | None = None,
        movement_type: MovementType | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Sequence[StockMovement], int]:
        return self.movements.list(
            limit=limit,
            offset=offset,
            product_id=product_id,
            movement_type=movement_type,
            start=start,
            end=end,
        )
