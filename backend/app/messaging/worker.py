"""Inventory worker: answers the Order & Checkout service through RabbitMQ.

Run with `python -m app.messaging.worker`. It shares the API's code and database: the monolith
stays one codebase, with one more process that consumes messages.

Delivery guarantees:
- Messages are acknowledged only after the database commit and after the answer is published
  with publisher confirms, so a crash in between causes a redelivery, never a lost answer.
- Redeliveries are harmless: the reservation service is idempotent on the order id and the
  answer is rebuilt from what was stored the first time.
- A message that fails with an unexpected error is retried after a delay
  (`inventory.orders.retry`, which dead-letters back to the main queue) up to
  `WORKER_MAX_RETRIES` times, then parked in `inventory.orders.dlq` for a person to look at.
- A message that can never succeed (invalid JSON or contract) goes to the dead letter queue
  at once.
"""

import logging
import signal
import time
from collections.abc import Callable
from typing import Any

import pika
from pika.adapters.blocking_connection import BlockingChannel
from pika.exceptions import AMQPChannelError, AMQPConnectionError
from pika.spec import Basic, BasicProperties
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.messaging.events import ORDER_CANCELLED, ORDER_PLACED, Envelope
from app.messaging.handlers import InvalidMessageError, handle_message

logger = logging.getLogger(__name__)

RETRY_COUNT_HEADER = "x-retry-count"


class InventoryWorker:
    def __init__(self, settings: Settings, session_factory: Callable[[], Session]) -> None:
        self.settings = settings
        self.session_factory = session_factory
        self.queue = settings.worker_queue
        self.retry_queue = f"{self.queue}.retry"
        self.dead_letter_queue = f"{self.queue}.dlq"
        self._channel: BlockingChannel | None = None
        self._stopping = False

    def declare_topology(self, channel: BlockingChannel) -> None:
        """Declares what this worker consumes. Declarations are idempotent."""
        exchange = self.settings.messaging_exchange
        channel.exchange_declare(exchange=exchange, exchange_type="topic", durable=True)
        channel.queue_declare(queue=self.queue, durable=True)
        for routing_key in (ORDER_PLACED, ORDER_CANCELLED):
            channel.queue_bind(queue=self.queue, exchange=exchange, routing_key=routing_key)
        # Messages wait here for the retry delay, then go back to the main queue.
        channel.queue_declare(
            queue=self.retry_queue,
            durable=True,
            arguments={
                "x-message-ttl": self.settings.worker_retry_delay_ms,
                "x-dead-letter-exchange": "",
                "x-dead-letter-routing-key": self.queue,
            },
        )
        channel.queue_declare(queue=self.dead_letter_queue, durable=True)

    def on_message(
        self,
        channel: BlockingChannel,
        method: Basic.Deliver,
        properties: BasicProperties,
        body: bytes,
    ) -> None:
        raw_key = method.routing_key or ""
        routing_key = raw_key.decode() if isinstance(raw_key, bytes) else raw_key
        try:
            answer = handle_message(routing_key, body, self.session_factory)
            self.publish(channel, answer)
        except InvalidMessageError as error:
            logger.error(
                "invalid message sent to the dead letter queue",
                extra={"routing_key": routing_key, "error": str(error)},
            )
            self._park(channel, properties, body, routing_key, str(error))
        except Exception as error:
            self._retry_or_park(channel, properties, body, routing_key, error)
        # Acked only now: the answer, the retry copy or the parked copy is confirmed by the broker.
        channel.basic_ack(delivery_tag=method.delivery_tag or 0)

    def publish(self, channel: BlockingChannel, event: Envelope) -> None:
        channel.basic_publish(
            exchange=self.settings.messaging_exchange,
            routing_key=event.type,
            body=event.model_dump_json().encode(),
            properties=BasicProperties(
                content_type="application/json",
                delivery_mode=pika.DeliveryMode.Persistent,
                message_id=event.id,
                type=event.type,
            ),
        )
        logger.info(
            "event published",
            extra={"event_type": event.type, "event_id": event.id, **event.data_summary()},
        )

    def _retry_or_park(
        self,
        channel: BlockingChannel,
        properties: BasicProperties,
        body: bytes,
        routing_key: str,
        error: Exception,
    ) -> None:
        headers: dict[str, Any] = dict(properties.headers or {})
        attempt = int(headers.get(RETRY_COUNT_HEADER, 0)) + 1
        if attempt > self.settings.worker_max_retries:
            logger.exception(
                "message failed after every retry; sent to the dead letter queue",
                extra={"routing_key": routing_key, "attempts": attempt},
            )
            self._park(channel, properties, body, routing_key, repr(error))
            return
        logger.warning(
            "message failed; retrying later",
            extra={"routing_key": routing_key, "attempt": attempt, "error": repr(error)},
        )
        headers[RETRY_COUNT_HEADER] = attempt
        channel.basic_publish(
            exchange="",
            routing_key=self.retry_queue,
            body=body,
            properties=self._copy(properties, headers),
        )

    def _park(
        self,
        channel: BlockingChannel,
        properties: BasicProperties,
        body: bytes,
        routing_key: str,
        reason: str,
    ) -> None:
        headers: dict[str, Any] = dict(properties.headers or {})
        headers.update({"x-original-routing-key": routing_key, "x-error": reason[:1000]})
        channel.basic_publish(
            exchange="",
            routing_key=self.dead_letter_queue,
            body=body,
            properties=self._copy(properties, headers),
        )

    @staticmethod
    def _copy(properties: BasicProperties, headers: dict[str, Any]) -> BasicProperties:
        return BasicProperties(
            content_type=properties.content_type,
            delivery_mode=pika.DeliveryMode.Persistent,
            message_id=properties.message_id,
            type=properties.type,
            headers=headers,
        )

    def run(self) -> None:
        """Consumes until stopped, reconnecting with backoff when the broker goes away."""
        backoff = 1.0
        while not self._stopping:
            try:
                connection = pika.BlockingConnection(pika.URLParameters(self.settings.rabbitmq_url))
            except AMQPConnectionError:
                logger.warning("RabbitMQ unreachable; retrying", extra={"retry_in_s": backoff})
                time.sleep(backoff)
                backoff = min(backoff * 2, 30.0)
                continue
            backoff = 1.0
            try:
                channel = connection.channel()
                # Publishes raise if the broker does not confirm them, so nothing is acked
                # before its answer is safely stored by RabbitMQ.
                channel.confirm_delivery()
                channel.basic_qos(prefetch_count=self.settings.worker_prefetch)
                self.declare_topology(channel)
                channel.basic_consume(queue=self.queue, on_message_callback=self.on_message)
                self._channel = channel
                logger.info("inventory worker consuming", extra={"queue": self.queue})
                channel.start_consuming()
            except (AMQPConnectionError, AMQPChannelError):
                # Unacked messages are redelivered by the broker after the reconnect.
                logger.warning("lost the RabbitMQ connection; reconnecting")
                time.sleep(backoff)
            finally:
                self._channel = None
                if connection.is_open:
                    connection.close()

    def stop(self, *_: object) -> None:
        self._stopping = True
        if self._channel is not None:
            self._channel.stop_consuming()


def main() -> None:
    from app.core.telemetry import setup_telemetry
    from app.db.session import SessionLocal, engine

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    setup_telemetry(None, engine, settings)

    worker = InventoryWorker(settings, SessionLocal)
    signal.signal(signal.SIGTERM, worker.stop)
    signal.signal(signal.SIGINT, worker.stop)
    worker.run()
    engine.dispose()


if __name__ == "__main__":
    main()
