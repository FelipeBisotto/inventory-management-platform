# Changelog

## Unreleased

### Changed

- Documentation covers the inventory worker everywhere: architecture and data model, functional
  requirements (FR-20 to FR-22), use case UC-08 and tests for BR-26 to BR-29.
- The LLM interpreter and the cloud deployment left the roadmap; the rule based assistant stays.

### Fixed

- `backend/.env.example` pointed to a Compose profile that no longer exists and lacked the worker
  settings.

## 2.1.0 (2026-12)

### Added

- Inventory worker (`python -m app.messaging.worker`) that reserves and releases stock for orders
  of the Order & Checkout service through RabbitMQ, idempotent on the order id, with retries and
  a dead letter queue (BR-26 to BR-29, ADR 0009).
- OpenTelemetry metrics and logs next to traces, exported to the shared observability stack of
  fbbstock-platform. Business counters for stock movements, units moved and rejected sales.
- `trace_id` and `span_id` in JSON logs written inside a request.

### Changed

- The bundled Jaeger container was replaced by the shared stack (OpenTelemetry Collector, Tempo,
  Prometheus, Loki and Grafana).

## 2.0.0 (2026-12)

A full refactor of the first version, focused on correctness, maintainability and delivery.

### Fixed

- Stock could be edited directly in the product form, so the movement history no longer explained
  the current quantity. Stock now only changes through movements.
- Revenue was calculated with the current product price; changing a price rewrote past revenue.
  Movements now store the price at the time of the sale.
- Two simultaneous sales of the last units could both pass the stock check. Stock changes now lock
  the product row.
- Period filters and monthly charts used naive datetimes in UTC, moving sales near midnight to the
  wrong day or month. Periods are now computed in the business time zone with half-open ranges.
- "Most moved products" ignored the selected period.
- The demo data loader ran on every API start, duplicating the movement history, and produced
  stock quantities inconsistent with the movements. It is now an idempotent script that only
  generates consistent history.
- The assistant's accent-insensitive search needed a PostgreSQL extension that was never
  installed. The migration now creates it.
- The assistant documentation promised expressions such as "this month" and "April 2025" that
  the parser did not support. They are implemented and tested.
- Every error was returned as `400`, including "not found". Errors now use `404`, `409` and `422`
  with a consistent JSON body, and the UI shows the server message.
- Product creation required a stock greater than zero although the rule allows zero.
- The frontend had hard-coded API URLs, a missing dependency and an import that failed on
  case-sensitive file systems.

### Added

- Versioned REST API (`/api/v1`) with pagination, search and filters.
- Alembic migrations, checked against the models in CI.
- Structured JSON logs with request ids, health probes and optional OpenTelemetry tracing.
- Movement report with CSV export; PDF stock report with pagination and totals.
- Unit, integration and concurrency tests on PostgreSQL (97% coverage) and frontend component
  tests.
- Docker images, Docker Compose, Makefile and GitHub Actions CI.
- Product, requirements, architecture, ADR and testing documentation, all in English.

### Changed

- The whole codebase, API and UI are in English.
- Backend reorganized into routers, services and repositories with domain errors.
- Frontend rebuilt with strict TypeScript, a typed API client, lazy loaded pages and an
  accessible, responsive layout.

## 1.0.0 (2025-05)

First version: product catalog, stock movements, dashboard, CSV/PDF reports and a rule based
assistant, built with FastAPI, PostgreSQL and React.
