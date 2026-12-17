# 0009. Inventory worker inside the monolith, idempotent on the order id

**Status:** accepted

## Context

The Order & Checkout service ([fbbstock-platform](https://github.com/FelipeBisotto/fbbstock-platform))
needs the inventory to reserve stock for an order and to give it back when the order is
cancelled. The two talk through RabbitMQ, which delivers messages at least once: a message can
arrive twice, or a cancellation can arrive before the order it cancels.

## Decision

- The inventory stays one codebase. A second process, the inventory worker, consumes
  `order.placed` and `order.cancelled` and reuses the same services, rules and row locks as the
  API. No business logic is duplicated.
- The order id is the idempotency key. An `order_reservations` row stores what was done for each
  order (reserved with the price of each line, rejected with a reason, released, or cancelled
  before arrival), and a repeated message is answered from it.
- A whole order is reserved in one transaction, locking products in id order to avoid deadlocks.
- The answer is published after the commit with publisher confirms, and the incoming message is
  acked only after that. If the process dies in between, the message is redelivered and the
  stored answer is published again, so no outbox table is needed on this side.
- Failures are retried through a delayed retry queue and then parked in a dead letter queue.

## Consequences

- Stock can never be taken or returned twice, and a late order cannot take stock after its
  cancellation.
- The Order & Checkout service may receive the same answer twice and must handle it idempotently.
- The worker is deployed and scaled separately from the API, from the same image.
- A product price change between placing and reserving an order is the inventory's concern: the
  reserved price is the one in `stock.reserved`.
