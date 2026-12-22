# Architecture

## Overview

FbbStock is a single page application talking to a REST API that owns all business rules and
persists data in PostgreSQL. An optional worker, from the same codebase, applies the same rules to
orders that arrive through RabbitMQ.

```mermaid
flowchart LR
    Browser --> Web["Web app (React, served by nginx)"]
    Web -- "JSON over HTTP /api/v1" --> API["API (FastAPI + Uvicorn)"]
    API --> DB[(PostgreSQL)]
    Worker["Inventory worker"] --> DB
    MQ[(RabbitMQ)] <--> Worker
    API & Worker -. OTLP .-> Collector["OpenTelemetry Collector (fbbstock-platform)"]
```

## Backend layers

```mermaid
flowchart TB
    subgraph HTTP
        MW[Middleware<br/>request id, access log, CORS]
        R[Routers<br/>app/api/v1]
        EH[Error handlers<br/>app/api/errors.py]
    end
    subgraph Domain
        S[Services<br/>app/services]
        P[Assistant parser<br/>app/services/agent]
        E[Domain errors<br/>app/core/errors.py]
    end
    subgraph Data
        RP[Repositories<br/>app/repositories]
        M[Models<br/>app/models]
    end
    MW --> R --> S
    S --> P
    S --> RP --> M
    S -. raises .-> E -. mapped by .-> EH
```

| Layer | Responsibility | Does not |
|---|---|---|
| Routers | Parse and validate HTTP input (Pydantic), call one service, serialize the response. | Contain business rules or SQL. |
| Services | Apply business rules, own the transaction (`commit`), raise domain errors. | Know about HTTP status codes. |
| Repositories | Build SQLAlchemy queries, including aggregates for the dashboard. | Commit or apply rules. |
| Models | Map tables, declare constraints and indexes. | Contain behavior beyond simple derived values. |

Because services raise `NotFoundError`, `ConflictError` or `BusinessRuleError` instead of
`HTTPException`, the same services are reused by the assistant, the inventory worker and scripts, and the HTTP
mapping lives in one place.

## Request flow: registering a sale

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Router
    participant S as InventoryService
    participant DB as PostgreSQL
    C->>R: POST /api/v1/stock-movements {product_id, type: outbound, quantity}
    R->>R: validate body (positive int, valid type)
    R->>S: register_movement(data)
    S->>DB: SELECT product ... FOR UPDATE (row lock)
    alt quantity > stock
        S-->>R: InsufficientStockError
        R-->>C: 422 {"error": {"code": "insufficient_stock", ...}}
    else enough stock
        S->>DB: UPDATE products SET quantity = quantity - n
        S->>DB: INSERT stock_movements (unit_price = current price)
        S->>DB: COMMIT (releases the lock)
        R-->>C: 201 movement
    end
```

## Orders through RabbitMQ: the inventory worker

The inventory takes part in the order saga of the Order & Checkout service
([fbbstock-platform](https://github.com/FelipeBisotto/fbbstock-platform)). The same codebase runs
a second process, `python -m app.messaging.worker`, that consumes order events and answers with
stock events ([ADR 0009](adr/0009-inventory-worker-inside-the-monolith.md)).

```mermaid
sequenceDiagram
    participant O as Order & Checkout
    participant MQ as RabbitMQ (fbbstock.events)
    participant W as Inventory worker
    participant DB as PostgreSQL
    O->>MQ: order.placed {order_id, items}
    MQ->>W: deliver (inventory.orders)
    W->>DB: lock reservation row by order_id
    alt already handled
        W->>DB: read the stored outcome
    else new order
        W->>DB: lock products in id order, apply outbound movements
        W->>DB: INSERT order_reservations (reserved or rejected), COMMIT
    end
    W->>MQ: stock.reserved {items, unit prices, total} or stock.rejected {reason}
    MQ-->>W: publisher confirm
    W->>MQ: ack order.placed
    MQ->>O: stock.reserved / stock.rejected
```

| Event | Direction | Data |
|---|---|---|
| `order.placed` | consumed | `order_id`, `items: [{product_id, quantity}]` |
| `order.cancelled` | consumed | `order_id` |
| `stock.reserved` | published | `order_id`, `items: [{product_id, quantity, unit_price}]`, `total` |
| `stock.rejected` | published | `order_id`, `reason_code` (`insufficient_stock`, `product_not_found`, `order_cancelled`), `reason` |
| `stock.released` | published | `order_id` |

Every message is a JSON envelope `{id, type, version, occurred_at, data}`; the envelope id is the
AMQP message id. Delivery is at least once, and handling is idempotent on the order id:

- The message is acked only after the commit and after the answer is confirmed by the broker.
- A redelivered message finds its `order_reservations` row and gets the stored answer again.
- An unexpected error sends the message to `inventory.orders.retry`, which returns it to the main
  queue after `WORKER_RETRY_DELAY_MS`; after `WORKER_MAX_RETRIES` it is parked in
  `inventory.orders.dlq`. Invalid messages are parked at once.
- Trace context travels in message headers, so one trace covers the order service, the broker and
  the inventory.

## Data model

```mermaid
erDiagram
    products ||--o{ stock_movements : "has"
    products {
        int id PK
        varchar name "unique on lower(name)"
        text description
        varchar category
        numeric unit_price "> 0"
        int quantity ">= 0, changed only by movements"
        timestamptz created_at
        timestamptz updated_at
    }
    stock_movements {
        int id PK
        int product_id FK "ON DELETE RESTRICT"
        movement_type type "inbound | outbound"
        int quantity "> 0"
        numeric unit_price "price snapshot"
        timestamptz occurred_at "indexed"
    }
    order_reservations {
        varchar order_id PK "idempotency key"
        reservation_status status "reserved | rejected | released | cancelled"
        jsonb items "product, quantity and price of each line"
        varchar reason_code
        text reason
        timestamptz created_at
        timestamptz updated_at
    }
```

Indexes: `stock_movements(occurred_at)` for period queries and
`stock_movements(product_id, occurred_at)` for a product's history.

`order_reservations` has no foreign key to `products`: it is the record of what was answered to
another service, and the stock itself always changes through `stock_movements`.

## Cross-cutting concerns

### Error model

Every error response has the same shape, so the frontend shows `error.message` without special
cases:

```json
{ "error": { "code": "validation_error", "message": "unit_price: Input should be greater than 0", "details": [...] } }
```

| Status | When |
|---|---|
| 404 `not_found` | Product does not exist |
| 409 `conflict` | Duplicate name, deleting a product with history |
| 422 `validation_error` | Invalid input |
| 422 `business_rule_violation` / `insufficient_stock` / `command_not_understood` | Valid input that breaks a rule |
| 500 `internal_error` | Unexpected; details only in the logs, linked by request id |

### Time

Timestamps are stored as `timestamptz` (UTC). Business days and months are computed in
`BUSINESS_TIMEZONE`. A period `[start, end]` becomes the half-open range
`[start 00:00, end + 1 day 00:00)` in that zone, so no movement is lost at the end of the day
(see [ADR 0005](adr/0005-business-time-zone-and-half-open-ranges.md)).

### Observability

- **Logs**: one JSON line per event with `request_id`, plus one access log per request with
  method, path, status and duration. Inside a request, lines also carry `trace_id` and `span_id`.
- **OpenTelemetry** (`OTEL_ENABLED=true`): traces, metrics and logs are exported over OTLP/HTTP to
  one endpoint, normally the collector of the shared stack in
  [fbbstock-platform](https://github.com/FelipeBisotto/fbbstock-platform).
  - Traces: FastAPI requests, SQLAlchemy queries and RabbitMQ messages.
  - Metrics: HTTP server metrics plus business counters in `app/core/metrics.py`
    (`fbbstock.stock_movements`, `fbbstock.stock_movement.units`,
    `fbbstock.stock_movements.rejected`).
  - Logs: every record, linked to the active trace and span.
- **Health**: `/health/live` (process up) and `/health/ready` (database reachable), used by the
  Docker health check.

### Configuration

All settings come from environment variables, validated at startup by `pydantic-settings`
([app/core/config.py](../backend/app/core/config.py)). No secret is committed: only
`.env.example` files are versioned.

## Frontend

```text
src/
  api/          axios instance, ApiError, typed endpoint functions
  lib/          useAsync (loading, errors, stale response protection), Zod schemas, formatting
  components/   Layout, Modal, Field, Pagination, Alert, KPI cards
  pages/        one lazily loaded route per page
```

- **Validation twice**: Zod schemas mirror the business rules for immediate feedback, and the API
  validates again; API error messages are shown as they come.
- **No stale data**: `useAsync` ignores responses of outdated requests, so fast filter changes
  never overwrite newer results.
- **Code splitting**: each page is a separate chunk; the charting library is only loaded on the
  dashboard.
- **Formatting**: currency and dates use `Intl` with configurable locale and currency.

## Deployment

Both images are multi-stage and run as non-root users. The API container runs
`alembic upgrade head` before starting Uvicorn, so a new version never serves an outdated schema.
The web image is a static build served by nginx with long-lived caching for hashed assets and a
fallback to `index.html` for client-side routes.
