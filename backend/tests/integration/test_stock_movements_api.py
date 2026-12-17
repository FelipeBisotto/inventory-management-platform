from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import MovementType
from tests.integration.helpers import TZ, add_movement

pytestmark = pytest.mark.integration

URL = "/api/v1/stock-movements"


def register(client: TestClient, product_id: int, type_: str, quantity: object):  # type: ignore[no-untyped-def]
    return client.post(URL, json={"product_id": product_id, "type": type_, "quantity": quantity})


def stock_of(client: TestClient, product_id: int) -> int:
    return int(client.get(f"/api/v1/products/{product_id}").json()["quantity"])


def test_inbound_increases_stock(client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product(quantity=10, unit_price=25)

    response = register(client, product.id, "inbound", 5)

    assert response.status_code == 201
    body = response.json()
    assert body["product_name"] == product.name
    assert body["unit_price"] == 25.0
    assert body["total_value"] == 125.0
    assert body["occurred_at"]  # set by the server (BR-16)
    assert stock_of(client, product.id) == 15  # BR-14


def test_outbound_decreases_stock(client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product(quantity=10)
    assert register(client, product.id, "outbound", 4).status_code == 201
    assert stock_of(client, product.id) == 6


def test_outbound_can_empty_the_stock(client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product(quantity=3)
    assert register(client, product.id, "outbound", 3).status_code == 201
    assert stock_of(client, product.id) == 0


def test_outbound_above_stock_is_rejected_and_stock_unchanged(
    client: TestClient,
    make_product,  # type: ignore[no-untyped-def]
) -> None:
    product = make_product(quantity=3)

    response = register(client, product.id, "outbound", 4)

    assert response.status_code == 422  # BR-13
    assert response.json()["error"]["code"] == "insufficient_stock"
    assert "available 3" in response.json()["error"]["message"]
    assert stock_of(client, product.id) == 3


def test_unknown_product_returns_404(client: TestClient) -> None:
    assert register(client, 999999, "inbound", 1).status_code == 404  # BR-10


@pytest.mark.parametrize("quantity", [0, -5, 1.5, "3"])
def test_quantity_must_be_positive_integer(
    client: TestClient,
    make_product,
    quantity: object,  # type: ignore[no-untyped-def]
) -> None:
    product = make_product()
    assert register(client, product.id, "inbound", quantity).status_code == 422  # BR-11


def test_type_must_be_inbound_or_outbound(client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product()
    assert register(client, product.id, "transfer", 1).status_code == 422  # BR-12


def test_movement_keeps_the_price_at_the_time(client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product(unit_price=100)
    register(client, product.id, "outbound", 1)
    client.patch(f"/api/v1/products/{product.id}", json={"unit_price": 150})

    movement = client.get(URL, params={"product_id": product.id}).json()["items"][0]

    assert movement["unit_price"] == 100.0  # BR-17


def test_movements_are_immutable(client: TestClient, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product()
    movement_id = register(client, product.id, "inbound", 1).json()["id"]

    assert client.patch(f"{URL}/{movement_id}", json={"quantity": 9}).status_code in (404, 405)
    assert client.delete(f"{URL}/{movement_id}").status_code in (404, 405)  # BR-15


def test_list_filters_by_product_type_and_period(
    client: TestClient,
    session: Session,
    make_product,  # type: ignore[no-untyped-def]
) -> None:
    a, b = make_product(), make_product()
    add_movement(session, a, MovementType.INBOUND, 5, datetime(2025, 3, 10, 10, tzinfo=TZ))
    add_movement(session, a, MovementType.OUTBOUND, 2, datetime(2025, 3, 31, 23, 30, tzinfo=TZ))
    add_movement(session, a, MovementType.OUTBOUND, 1, datetime(2025, 4, 1, 0, 30, tzinfo=TZ))
    add_movement(session, b, MovementType.OUTBOUND, 1, datetime(2025, 3, 15, tzinfo=TZ))

    def total(**params: object) -> int:
        return int(client.get(URL, params=params).json()["total"])

    assert total(product_id=a.id) == 3
    assert total(product_id=a.id, type="outbound") == 2
    # The end day is inclusive, in the business time zone.
    assert total(product_id=a.id, start="2025-03-01", end="2025-03-31") == 2
    assert total(start="2025-04-01") == 1
    assert client.get(URL, params={"start": "2025-04-02", "end": "2025-04-01"}).status_code == 422


def test_list_is_newest_first(client: TestClient, session: Session, make_product) -> None:  # type: ignore[no-untyped-def]
    product = make_product()
    old = add_movement(session, product, MovementType.INBOUND, 1, datetime(2024, 1, 1, tzinfo=TZ))
    new = add_movement(session, product, MovementType.INBOUND, 1, datetime(2025, 1, 1, tzinfo=TZ))

    ids = [m["id"] for m in client.get(URL, params={"product_id": product.id}).json()["items"]]

    assert ids == [new.id, old.id]


class _RecordingCounter:
    def __init__(self) -> None:
        self.calls: list[tuple[int, dict[str, str] | None]] = []

    def add(self, amount: int, attributes: dict[str, str] | None = None) -> None:
        self.calls.append((amount, attributes))


def test_movements_are_counted_in_business_metrics(  # type: ignore[no-untyped-def]
    client: TestClient, make_product, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core import metrics

    counted, units, rejected = _RecordingCounter(), _RecordingCounter(), _RecordingCounter()
    monkeypatch.setattr(metrics, "stock_movements", counted)
    monkeypatch.setattr(metrics, "stock_movement_units", units)
    monkeypatch.setattr(metrics, "rejected_outbound_movements", rejected)
    product = make_product(quantity=5)

    assert register(client, product.id, "outbound", 3).status_code == 201
    assert register(client, product.id, "outbound", 10).status_code == 422

    assert counted.calls == [(1, {"movement.type": "outbound"})]
    assert units.calls == [(3, {"movement.type": "outbound"})]
    assert rejected.calls == [(1, None)]
