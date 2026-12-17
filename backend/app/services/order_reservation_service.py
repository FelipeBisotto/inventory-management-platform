"""Stock reservation for orders placed in the Order & Checkout service.

This is the inventory's side of the order saga. Every method is idempotent on the order id:
running it again for the same order returns the outcome stored the first time and changes
nothing, so the message broker may deliver a message more than once.

Business rules:
- BR-26: an order is reserved entirely or not at all; a missing product or a line larger than
  the available stock rejects the whole order and leaves the stock untouched.
- BR-27: a reservation is made at most once per order, and released at most once.
- BR-28: cancelling a reserved order returns its stock through inbound movements (compensation).
- BR-29: an order cancelled before its reservation arrives is never reserved afterwards.
"""

import logging
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import InsufficientStockError
from app.models import MovementType, OrderReservation, ReservationStatus, StockMovement
from app.repositories.order_reservation_repository import OrderReservationRepository
from app.services.inventory_service import InventoryService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OrderLine:
    product_id: int
    quantity: int


@dataclass(frozen=True)
class ReservationOutcome:
    """What the inventory answers for an order, as stored in its reservation."""

    order_id: str
    status: ReservationStatus
    items: list[dict[str, Any]] = field(default_factory=list)
    reason_code: str | None = None
    reason: str | None = None

    @classmethod
    def of(cls, reservation: OrderReservation) -> "ReservationOutcome":
        return cls(
            order_id=reservation.order_id,
            status=reservation.status,
            items=list(reservation.items),
            reason_code=reservation.reason_code,
            reason=reservation.reason,
        )

    @property
    def total(self) -> Decimal:
        return sum(
            (Decimal(item["unit_price"]) * item["quantity"] for item in self.items),
            Decimal("0"),
        )


class OrderReservationService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.inventory = InventoryService(session)
        self.reservations = OrderReservationRepository(session)

    def reserve(self, order_id: str, lines: Iterable[OrderLine]) -> ReservationOutcome:
        lines = list(lines)
        existing = self.reservations.get_for_update(order_id)
        if existing is not None:
            # BR-27 / BR-29: a redelivered message, or an order already cancelled.
            if existing.status is ReservationStatus.CANCELLED:
                return ReservationOutcome(
                    order_id,
                    ReservationStatus.REJECTED,
                    reason_code="order_cancelled",
                    reason="The order was cancelled before its stock was reserved.",
                )
            return ReservationOutcome.of(existing)

        # Lines for the same product are merged, so the stock check sees the real total.
        quantities: Counter[int] = Counter()
        for line in lines:
            quantities[line.product_id] += line.quantity

        products = self.inventory.products.get_many_for_update(quantities)
        missing = sorted(set(quantities) - set(products))
        movements: list[StockMovement] = []
        if missing:
            reservation = self._rejected(
                order_id, "product_not_found", f"Products not found: {missing}."
            )
        else:
            try:
                for product_id in sorted(quantities):
                    movements.append(
                        self.inventory.apply_movement(
                            products[product_id], MovementType.OUTBOUND, quantities[product_id]
                        )
                    )
            except InsufficientStockError as error:
                # BR-26: undo the lines already applied; the order is rejected as a whole.
                self.session.rollback()
                movements = []
                reservation = self._rejected(order_id, "insufficient_stock", error.message)
            else:
                reservation = OrderReservation(
                    order_id=order_id,
                    status=ReservationStatus.RESERVED,
                    items=[
                        {
                            "product_id": movement.product_id,
                            "quantity": movement.quantity,
                            "unit_price": str(movement.unit_price),
                        }
                        for movement in movements
                    ],
                )

        return self._save(reservation, movements, retry=lambda: self.reserve(order_id, lines))

    def release(self, order_id: str) -> ReservationOutcome:
        existing = self.reservations.get_for_update(order_id)
        if existing is None:
            # BR-29: the cancellation overtook the order; remember it so it is never reserved.
            reservation = OrderReservation(
                order_id=order_id, status=ReservationStatus.CANCELLED, items=[]
            )
            return self._save(reservation, [], retry=lambda: self.release(order_id))

        if existing.status is not ReservationStatus.RESERVED:
            # BR-27: already released, rejected or cancelled; nothing to give back.
            return ReservationOutcome.of(existing)

        # BR-28: compensation. Stock goes back through the ledger, never by editing quantities.
        products = self.inventory.products.get_many_for_update(
            item["product_id"] for item in existing.items
        )
        movements = [
            self.inventory.apply_movement(
                products[item["product_id"]], MovementType.INBOUND, item["quantity"]
            )
            for item in existing.items
        ]
        existing.status = ReservationStatus.RELEASED
        return self._save(existing, movements, retry=lambda: self.release(order_id))

    def _rejected(self, order_id: str, code: str, reason: str) -> OrderReservation:
        return OrderReservation(
            order_id=order_id,
            status=ReservationStatus.REJECTED,
            items=[],
            reason_code=code,
            reason=reason,
        )

    def _save(
        self,
        reservation: OrderReservation,
        movements: list[StockMovement],
        retry: Callable[[], ReservationOutcome],
    ) -> ReservationOutcome:
        try:
            self.session.add(reservation)
            self.session.commit()
        except IntegrityError:
            # Two deliveries of the same message raced to create the reservation; the loser
            # starts over and finds the winner's row.
            self.session.rollback()
            return retry()

        for movement in movements:
            self.inventory.record_committed(movement)
        logger.info(
            "order reservation updated",
            extra={"order_id": reservation.order_id, "status": reservation.status.value},
        )
        return ReservationOutcome.of(reservation)
