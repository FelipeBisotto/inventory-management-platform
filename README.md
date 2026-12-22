# FbbStock: Inventory Management Platform

[![CI](https://github.com/FelipeBisotto/inventory-management-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/FelipeBisotto/inventory-management-platform/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)

FbbStock is a full stack inventory management platform for small and medium businesses. It keeps
a product catalog, records every stock movement in an auditable ledger, shows sales performance on
a dashboard, exports reports, and lets users operate the stock in plain English through an
assistant.

![Dashboard](docs/images/dashboard.png)

## Product overview

### The problem

Small businesses often control stock in spreadsheets. Quantities are typed by hand, nobody knows
who changed what, sales reports drift from reality when prices change, and two people selling the
last unit at the same time leave the stock negative.

### The solution

FbbStock treats stock as a **ledger**: the quantity of a product only changes through immutable
inbound (restock) and outbound (sale) movements. Each movement stores the price at the time it
happened, so revenue reports stay correct forever, and concurrent sales are serialized by the
database so the stock can never go below zero.

### Who uses it

| Persona | Needs | Where in the app |
|---|---|---|
| Store operator | Register restocks and sales quickly, avoid selling what is not in stock | Stock movements, Assistant |
| Inventory manager | Keep the catalog and prices up to date, spot low stock | Products |
| Owner | Know revenue, best sellers and how much money is tied up in stock | Dashboard, Reports |

### Features

- **Product catalog**: create, edit, search and paginate products. Names are unique (case
  insensitive), prices must be positive, and products with history cannot be deleted.
- **Stock movements**: inbound and outbound movements update the stock atomically. Outbound
  movements larger than the available stock are rejected. Movements cannot be edited or deleted.
- **Dashboard**: revenue, items sold, stock value, monthly sales chart (months without sales show
  as zero), most moved products and current stock for any period (default: last 12 months).
- **Reports**: current stock as JSON, CSV or PDF, and movement history for a period as JSON or CSV.
- **Orders through RabbitMQ**: an inventory worker reserves stock for orders placed in the
  Order & Checkout service of [fbbstock-platform](https://github.com/FelipeBisotto/fbbstock-platform),
  all or nothing, and gives it back when an order is cancelled. Messages may arrive twice or out of
  order without ever moving stock twice.
- **Assistant**: commands such as `sell 3 Notebook Pro 14`, `restock 10 wireless mouse`,
  `sales last month` or `sales from 2026-01-01 to 2026-03-31`. It is case and accent insensitive
  and goes through exactly the same business rules as the rest of the API.

| Products | Stock movements | Assistant |
|---|---|---|
| ![Products](docs/images/products.png) | ![Movements](docs/images/movements.png) | ![Assistant](docs/images/assistant.png) |

## Architecture

```mermaid
flowchart LR
    U[Browser] --> W["Web app<br/>React + TypeScript<br/>(nginx)"]
    W -- "REST /api/v1 (JSON)" --> A
    subgraph A["API (FastAPI)"]
        direction TB
        R[Routers<br/>HTTP, validation] --> S[Services<br/>business rules, transactions]
        S --> RP[Repositories<br/>SQLAlchemy queries]
        S --> AG[Assistant<br/>command interpreter]
        AG --> S
    end
    RP --> DB[(PostgreSQL)]
    WK["Inventory worker<br/>(same codebase)"] --> S
    MQ[(RabbitMQ)] <-- "order and stock events" --> WK
    A & WK -. "OTLP traces, metrics, logs (optional)" .-> O[Shared observability stack]
```

- **Layered backend**: routers only deal with HTTP; services own business rules and transaction
  boundaries and raise domain errors; repositories own SQL. A single error handler turns domain
  errors into a consistent JSON shape: `{"error": {"code", "message", "details"}}`.
- **Data integrity in the database too**: check constraints (positive prices and quantities,
  non-negative stock), a case-insensitive unique index on product names, a `RESTRICT` foreign key
  and an enum for movement types back up the application rules.
- **Concurrency**: stock changes lock the product row (`SELECT ... FOR UPDATE`). A test fires 8
  simultaneous sales at the same product and proves the stock never goes negative.
- **Time zones**: timestamps are stored in UTC; days and months for reports are computed in the
  business time zone (default `America/Sao_Paulo`) with half-open ranges, so a sale at 23:30 on
  the last day of the month is counted in that month.
- **Observability**: JSON structured logs with a request id (also returned in the `X-Request-ID`
  header), liveness and readiness probes, and optional OpenTelemetry export of traces, metrics (HTTP and
  business metrics such as units sold) and logs linked to their traces.

More detail in [docs/architecture.md](docs/architecture.md) and in the
[architecture decision records](docs/adr).

## Tech stack

| Layer | Technologies |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy 2 (typed), Alembic, Pydantic v2, psycopg 3, pika, fpdf2 |
| Database | PostgreSQL 17 |
| Messaging | RabbitMQ (order events, optional) |
| Frontend | React 19, TypeScript (strict), Vite, React Router, Recharts, Zod, Axios |
| Quality | pytest, Vitest, Testing Library, Ruff, mypy (strict), ESLint, Prettier |
| Delivery | Docker (multi-stage, non-root), Docker Compose, GitHub Actions, OpenTelemetry |

## Getting started

### With Docker (recommended)

```bash
docker compose up --build -d db api web seed
```

| Service | URL |
|---|---|
| Web app | http://localhost:8080 |
| API docs (Swagger UI) | http://localhost:8000/docs |
| Health | http://localhost:8000/health/ready |

The `seed` job loads 12 products with one year of consistent history. Run it again with
`make seed` to start over.

To see traces, metrics and logs, start the shared observability stack from
[fbbstock-platform](https://github.com/FelipeBisotto/fbbstock-platform) (`make up` there), then run
`OTEL_ENABLED=true docker compose up --build -d db api web seed` here and open Grafana at
http://localhost:3000.

To take part in the order flow, start RabbitMQ and Order & Checkout with `make up` in
fbbstock-platform, then add the inventory worker here:
`docker compose --profile messaging up --build -d db api web seed worker`.

### Local development

Requirements: Python 3.12 with [uv](https://docs.astral.sh/uv/), Node.js 22, PostgreSQL 17
(or `docker compose up -d db`).

```bash
# API
cd backend
cp .env.example .env
uv sync
uv run alembic upgrade head
uv run python -m app.scripts.seed
uv run uvicorn app.main:app --reload      # http://localhost:8000/docs

# Web app (another terminal)
cd frontend
cp .env.example .env
npm ci
npm run dev                               # http://localhost:5173
```

## API

All endpoints are versioned under `/api/v1` and documented with OpenAPI at `/docs`.

| Method | Path | Description |
|---|---|---|
| `GET` | `/products?search=&category=&limit=&offset=` | List products (paginated) |
| `POST` | `/products` | Create a product with its opening stock |
| `GET` / `PATCH` | `/products/{id}` | Read or partially update a product (stock is not editable) |
| `DELETE` | `/products/{id}?confirm=true` | Delete a product without movements |
| `GET` | `/stock-movements?product_id=&type=&start=&end=` | Movement history (newest first) |
| `POST` | `/stock-movements` | Register an inbound or outbound movement |
| `GET` | `/dashboard?start=&end=` | KPIs, monthly sales, top products and stock |
| `GET` | `/reports/stock?format=json\|csv\|pdf` | Current stock report |
| `GET` | `/reports/movements?start=&end=&format=json\|csv` | Movements in a period |
| `POST` | `/assistant/commands` | Run a natural language command |

Example:

```bash
curl -X POST localhost:8000/api/v1/stock-movements \
  -H 'Content-Type: application/json' \
  -d '{"product_id": 1, "type": "outbound", "quantity": 500}'
```

```json
{
  "error": {
    "code": "insufficient_stock",
    "message": "Insufficient stock for 'Monitor 27\"': requested 500, available 20."
  }
}
```

## Testing

| Suite | What it covers | Numbers |
|---|---|---|
| Backend unit | Assistant parser, period and time zone logic, exporters, error mapping, telemetry, message worker | 55 tests |
| Backend integration | Every endpoint and business rule against a real PostgreSQL, migrations, concurrent sales, order reservations | 67 tests |
| Frontend | Validation, formatting, API errors, Products, Movements and Assistant pages | 24 tests |

Backend coverage is 95% and CI fails below 90%. Integration tests run each test inside a
transaction that is rolled back, so they are isolated and the whole suite runs in about 3 seconds.
See [docs/testing.md](docs/testing.md) for the strategy and the rule-to-test traceability matrix.

```bash
make check   # lint, type check and tests for backend and frontend
```

## Project structure

```text
backend/
  app/
    api/            routers, dependencies, error handlers, request middleware
    core/           settings, domain errors, logging, telemetry
    models/         SQLAlchemy models (Product, StockMovement, OrderReservation)
    schemas/        Pydantic request and response models
    repositories/   database queries
    services/       business rules (products, inventory, orders, dashboard, assistant)
    messaging/      RabbitMQ worker and event contracts
    exporters/      CSV and PDF generation
    scripts/        demo data seed
  migrations/       Alembic migrations
  tests/            unit and integration tests
frontend/
  src/
    api/            typed HTTP client and endpoints
    components/     layout and UI building blocks
    lib/            formatting, validation, data loading hook
    pages/          Dashboard, Products, Movements, Reports, Assistant
docs/               requirements, architecture, ADRs, testing, use cases
```

## Documentation

- [Requirements and business rules](docs/requirements.md)
- [Use cases](docs/use-cases.md)
- [Architecture](docs/architecture.md)
- [Architecture decision records](docs/adr)
- [Testing strategy](docs/testing.md)
- [Changelog](CHANGELOG.md)

## Roadmap

- Authentication and roles (operator, manager, owner).
- Low stock thresholds per product with notifications.

The project is complete as a portfolio piece and runs locally; these are possible next steps, not
commitments.

## Author

Designed and built by **Felipe Bento Bisotto**: [GitHub](https://github.com/FelipeBisotto) ·
[felipebisotto.com](https://felipebisotto.com)

Licensed under the [MIT License](LICENSE).
