"""Turns one incoming message into the inventory's answer. No broker code here."""

from collections.abc import Callable

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.messaging.events import (
    ORDER_CANCELLED,
    ORDER_PLACED,
    Envelope,
    OrderCancelledData,
    OrderPlacedData,
    outcome_event,
)
from app.services.order_reservation_service import OrderLine, OrderReservationService


class InvalidMessageError(Exception):
    """The message can never be processed (bad JSON, unknown type, broken contract).

    Retrying would not help, so the worker sends it straight to the dead letter queue.
    """


def handle_message(
    routing_key: str, body: bytes, session_factory: Callable[[], Session]
) -> Envelope:
    try:
        envelope = Envelope.model_validate_json(body)
    except ValidationError as error:
        raise InvalidMessageError(f"Invalid envelope: {error}") from error

    event_type = envelope.type or routing_key
    with session_factory() as session:
        service = OrderReservationService(session)
        try:
            if event_type == ORDER_PLACED:
                placed = OrderPlacedData.model_validate(envelope.data)
                outcome = service.reserve(
                    str(placed.order_id),
                    [OrderLine(line.product_id, line.quantity) for line in placed.items],
                )
            elif event_type == ORDER_CANCELLED:
                cancelled = OrderCancelledData.model_validate(envelope.data)
                outcome = service.release(str(cancelled.order_id))
            else:
                raise InvalidMessageError(f"Unknown event type '{event_type}'.")
        except ValidationError as error:
            raise InvalidMessageError(f"Invalid '{event_type}' payload: {error}") from error
    return outcome_event(outcome)
