from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import pytest
from pika.spec import BasicProperties

from app.core.config import Settings
from app.messaging import worker as worker_module
from app.messaging.events import Envelope
from app.messaging.handlers import InvalidMessageError
from app.messaging.worker import RETRY_COUNT_HEADER, InventoryWorker


@dataclass
class FakeChannel:
    published: list[dict[str, Any]] = field(default_factory=list)
    acked: list[int] = field(default_factory=list)

    def basic_publish(self, **kwargs: Any) -> None:
        self.published.append(kwargs)

    def basic_ack(self, delivery_tag: int) -> None:
        self.acked.append(delivery_tag)


def deliver(
    worker: InventoryWorker, channel: FakeChannel, headers: dict[str, Any] | None = None
) -> None:
    method = SimpleNamespace(routing_key="order.placed", delivery_tag=7)
    properties = BasicProperties(message_id="m-1", type="order.placed", headers=headers)
    worker.on_message(channel, method, properties, b"{}")  # type: ignore[arg-type]


@pytest.fixture
def worker() -> InventoryWorker:
    return InventoryWorker(Settings(worker_max_retries=2), session_factory=lambda: None)  # type: ignore[arg-type, return-value]


def test_answer_is_published_before_the_message_is_acked(
    worker: InventoryWorker, monkeypatch: pytest.MonkeyPatch
) -> None:
    answer = Envelope(type="stock.reserved", data={"order_id": "o-1"})
    monkeypatch.setattr(worker_module, "handle_message", lambda *_: answer)
    channel = FakeChannel()

    deliver(worker, channel)

    [published] = channel.published
    assert published["exchange"] == "fbbstock.events"
    assert published["routing_key"] == "stock.reserved"
    assert published["properties"].message_id == answer.id
    assert channel.acked == [7]


def test_invalid_message_goes_straight_to_the_dead_letter_queue(
    worker: InventoryWorker, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object) -> Envelope:
        raise InvalidMessageError("bad payload")

    monkeypatch.setattr(worker_module, "handle_message", broken)
    channel = FakeChannel()

    deliver(worker, channel)

    [parked] = channel.published
    assert parked["routing_key"] == "inventory.orders.dlq"
    assert parked["properties"].headers["x-error"] == "bad payload"
    assert parked["properties"].headers["x-original-routing-key"] == "order.placed"
    assert channel.acked == [7]


def failing(*_: object) -> Envelope:
    raise RuntimeError("database unavailable")


def test_unexpected_error_is_retried_later(
    worker: InventoryWorker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worker_module, "handle_message", failing)
    channel = FakeChannel()

    deliver(worker, channel, headers={RETRY_COUNT_HEADER: 1})

    [retry] = channel.published
    assert retry["exchange"] == ""
    assert retry["routing_key"] == "inventory.orders.retry"
    assert retry["properties"].headers[RETRY_COUNT_HEADER] == 2
    assert retry["properties"].message_id == "m-1"
    assert channel.acked == [7]


def test_message_is_parked_after_the_last_retry(
    worker: InventoryWorker, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(worker_module, "handle_message", failing)
    channel = FakeChannel()

    deliver(worker, channel, headers={RETRY_COUNT_HEADER: 2})

    [parked] = channel.published
    assert parked["routing_key"] == "inventory.orders.dlq"
    assert "database unavailable" in parked["properties"].headers["x-error"]


def test_retry_queue_sends_messages_back_after_the_delay(worker: InventoryWorker) -> None:
    declared: dict[str, dict[str, Any]] = {}
    channel = SimpleNamespace(
        exchange_declare=lambda **_: None,
        queue_bind=lambda **_: None,
        queue_declare=lambda queue, durable, arguments=None: declared.update(
            {queue: arguments or {}}
        ),
    )

    worker.declare_topology(channel)  # type: ignore[arg-type]

    assert declared["inventory.orders.retry"] == {
        "x-message-ttl": 5000,
        "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": "inventory.orders",
    }
    assert set(declared) == {"inventory.orders", "inventory.orders.retry", "inventory.orders.dlq"}
