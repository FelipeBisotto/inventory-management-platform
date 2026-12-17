import uuid
from contextlib import nullcontext
from decimal import Decimal

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.messaging.events import Envelope
from app.messaging.handlers import InvalidMessageError, handle_message
from app.models import MovementType, Product, ReservationStatus, StockMovement
from app.services.order_reservation_service import OrderLine, OrderReservationService

pytestmark = pytest.mark.integration


def new_order_id() -> str:
    return str(uuid.uuid4())


def stock(session: Session, product: Product) -> int:
    session.refresh(product)
    return product.quantity


def movements_of(session: Session, product: Product, movement_type: MovementType) -> int:
    stmt = select(func.count()).where(
        StockMovement.product_id == product.id, StockMovement.type == movement_type
    )
    return int(session.scalar(stmt) or 0)


@pytest.fixture
def products(session: Session, make_product):  # type: ignore[no-untyped-def]
    keyboard = make_product(name="Keyboard", quantity=10, unit_price=Decimal("100.00"))
    mouse = make_product(name="Mouse", quantity=5, unit_price=Decimal("40.00"))
    # Committed (a savepoint release), so a rollback inside the service keeps them.
    session.commit()
    return keyboard, mouse


def test_reserve_takes_the_stock_of_every_line_with_its_price(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    keyboard, mouse = products
    service = OrderReservationService(session)

    outcome = service.reserve(new_order_id(), [OrderLine(keyboard.id, 2), OrderLine(mouse.id, 1)])

    assert outcome.status is ReservationStatus.RESERVED
    assert outcome.items == [
        {"product_id": keyboard.id, "quantity": 2, "unit_price": "100.00"},
        {"product_id": mouse.id, "quantity": 1, "unit_price": "40.00"},
    ]
    assert outcome.total == Decimal("240.00")
    assert stock(session, keyboard) == 8
    assert stock(session, mouse) == 4


def test_reserving_the_same_order_twice_changes_the_stock_once(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    keyboard, _ = products
    service = OrderReservationService(session)
    order_id = new_order_id()

    first = service.reserve(order_id, [OrderLine(keyboard.id, 3)])
    second = service.reserve(order_id, [OrderLine(keyboard.id, 3)])

    assert second == first
    assert stock(session, keyboard) == 7
    assert movements_of(session, keyboard, MovementType.OUTBOUND) == 1


def test_one_line_without_stock_rejects_the_whole_order(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    keyboard, mouse = products
    service = OrderReservationService(session)

    outcome = service.reserve(new_order_id(), [OrderLine(keyboard.id, 2), OrderLine(mouse.id, 6)])

    assert outcome.status is ReservationStatus.REJECTED
    assert outcome.reason_code == "insufficient_stock"
    assert "Mouse" in (outcome.reason or "")
    assert stock(session, keyboard) == 10  # BR-26: the keyboard line was undone
    assert stock(session, mouse) == 5


def test_a_rejected_order_stays_rejected_after_a_restock(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    _, mouse = products
    service = OrderReservationService(session)
    order_id = new_order_id()
    service.reserve(order_id, [OrderLine(mouse.id, 6)])
    mouse.quantity = 50
    session.commit()

    outcome = service.reserve(order_id, [OrderLine(mouse.id, 6)])

    assert outcome.status is ReservationStatus.REJECTED
    assert stock(session, mouse) == 50


def test_lines_of_the_same_product_are_checked_together(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    _, mouse = products
    service = OrderReservationService(session)

    outcome = service.reserve(new_order_id(), [OrderLine(mouse.id, 3), OrderLine(mouse.id, 3)])

    assert outcome.status is ReservationStatus.REJECTED
    assert stock(session, mouse) == 5


def test_an_unknown_product_rejects_the_order(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    keyboard, _ = products
    service = OrderReservationService(session)

    outcome = service.reserve(new_order_id(), [OrderLine(keyboard.id, 1), OrderLine(999_999, 1)])

    assert outcome.status is ReservationStatus.REJECTED
    assert outcome.reason_code == "product_not_found"
    assert stock(session, keyboard) == 10


def test_release_returns_the_stock_once(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    keyboard, mouse = products
    service = OrderReservationService(session)
    order_id = new_order_id()
    service.reserve(order_id, [OrderLine(keyboard.id, 4), OrderLine(mouse.id, 2)])

    first = service.release(order_id)
    second = service.release(order_id)

    assert first.status is ReservationStatus.RELEASED
    assert second.status is ReservationStatus.RELEASED
    assert stock(session, keyboard) == 10
    assert stock(session, mouse) == 5
    assert movements_of(session, keyboard, MovementType.INBOUND) == 1  # BR-28: through the ledger


def test_an_order_cancelled_before_its_reservation_is_never_reserved(
    session: Session, products
) -> None:  # type: ignore[no-untyped-def]
    keyboard, _ = products
    service = OrderReservationService(session)
    order_id = new_order_id()

    cancelled = service.release(order_id)
    placed = service.reserve(order_id, [OrderLine(keyboard.id, 1)])

    assert cancelled.status is ReservationStatus.CANCELLED
    assert placed.status is ReservationStatus.REJECTED
    assert placed.reason_code == "order_cancelled"
    assert stock(session, keyboard) == 10


def _message(event_type: str, data: dict[str, object]) -> bytes:
    return Envelope(type=event_type, data=data).model_dump_json().encode()


def test_order_placed_message_is_answered_with_stock_reserved(session: Session, products) -> None:  # type: ignore[no-untyped-def]
    keyboard, _ = products
    order_id = new_order_id()
    body = _message(
        "order.placed",
        {"order_id": order_id, "items": [{"product_id": keyboard.id, "quantity": 2}]},
    )

    answer = handle_message("order.placed", body, lambda: nullcontext(session))  # type: ignore[arg-type, return-value]

    assert answer.type == "stock.reserved"
    assert answer.data["order_id"] == order_id
    assert answer.data["total"] == "200.00"


def test_order_cancelled_message_is_answered_with_stock_released(
    session: Session, products
) -> None:  # type: ignore[no-untyped-def]
    order_id = new_order_id()
    body = _message("order.cancelled", {"order_id": order_id})

    answer = handle_message("order.cancelled", body, lambda: nullcontext(session))  # type: ignore[arg-type, return-value]

    assert answer.type == "stock.released"
    assert answer.data == {"order_id": order_id}


@pytest.mark.parametrize(
    ("event_type", "body"),
    [
        ("order.placed", b"not json"),
        (
            "order.placed",
            Envelope(type="order.placed", data={"items": []}).model_dump_json().encode(),
        ),
        ("order.shipped", Envelope(type="order.shipped", data={}).model_dump_json().encode()),
    ],
)
def test_broken_messages_are_rejected_as_invalid(
    session: Session, event_type: str, body: bytes
) -> None:
    with pytest.raises(InvalidMessageError):
        handle_message(event_type, body, lambda: nullcontext(session))  # type: ignore[arg-type, return-value]
