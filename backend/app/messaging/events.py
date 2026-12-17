"""Event contracts exchanged with the Order & Checkout service.

Every message is a JSON envelope `{id, type, version, occurred_at, data}` published to the topic
exchange `fbbstock.events` with the event type as routing key and the envelope id as message id.

Consumed:  order.placed     {order_id, items: [{product_id, quantity}]}
           order.cancelled  {order_id}
Published: stock.reserved   {order_id, items: [{product_id, quantity, unit_price}], total}
           stock.rejected   {order_id, reason_code, reason}
           stock.released   {order_id}
"""

import uuid
from datetime import UTC, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models import ReservationStatus
from app.services.order_reservation_service import ReservationOutcome

ORDER_PLACED = "order.placed"
ORDER_CANCELLED = "order.cancelled"
STOCK_RESERVED = "stock.reserved"
STOCK_REJECTED = "stock.rejected"
STOCK_RELEASED = "stock.released"


class Envelope(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    type: str
    version: int = 1
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    data: dict[str, Any]

    def data_summary(self) -> dict[str, Any]:
        """Fields worth putting in a log line."""
        return {key: self.data[key] for key in ("order_id", "reason_code") if key in self.data}


class OrderLineData(BaseModel):
    product_id: int = Field(gt=0)
    quantity: int = Field(gt=0)


class OrderPlacedData(BaseModel):
    order_id: uuid.UUID
    items: list[OrderLineData] = Field(min_length=1)


class OrderCancelledData(BaseModel):
    order_id: uuid.UUID


def outcome_event(outcome: ReservationOutcome) -> Envelope:
    """The event that tells the Order & Checkout service what happened to its order."""
    if outcome.status is ReservationStatus.RESERVED:
        return Envelope(
            type=STOCK_RESERVED,
            data={
                "order_id": outcome.order_id,
                "items": outcome.items,
                "total": str(outcome.total),
            },
        )
    if outcome.status is ReservationStatus.REJECTED:
        return Envelope(
            type=STOCK_REJECTED,
            data={
                "order_id": outcome.order_id,
                "reason_code": outcome.reason_code,
                "reason": outcome.reason,
            },
        )
    # RELEASED or CANCELLED: whatever was held for the order is free again.
    return Envelope(type=STOCK_RELEASED, data={"order_id": outcome.order_id})
