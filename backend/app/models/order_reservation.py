from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import DateTime, Enum, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.session import Base


class ReservationStatus(StrEnum):
    RESERVED = "reserved"  # stock was taken out for the order
    REJECTED = "rejected"  # the order could not be served; nothing changed
    RELEASED = "released"  # the order was cancelled after being reserved; stock was returned
    CANCELLED = "cancelled"  # the order was cancelled before any reservation reached us


class OrderReservation(Base):
    """The inventory's record of what it did for an order placed by the Order & Checkout service.

    The order id is the idempotency key: a message delivered twice finds this row and gets the
    same answer, so stock is never taken or returned twice (BR-26, BR-27).
    """

    __tablename__ = "order_reservations"

    order_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(
            ReservationStatus,
            name="reservation_status",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
    )
    # What was reserved, with the price snapshot of each line: [{product_id, quantity, unit_price}]
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False, default=list)
    reason_code: Mapped[str | None] = mapped_column(String(50))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
