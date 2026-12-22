# Testing strategy

## Goals

1. Every business rule in [requirements.md](requirements.md) is verified by at least one
   automated test.
2. Tests exercise the real database behavior the application depends on (locks, constraints,
   time zones), not mocks of it.
3. The suite is fast enough to run on every change: about 3 seconds for the backend and 4
   seconds for the frontend.

## Test levels

| Level | Tool | Scope | Where |
|---|---|---|---|
| Backend unit | pytest | Pure logic: assistant parser, period resolution, month filling, CSV/PDF exporters, error mapping, telemetry, worker ack, retry and dead letter rules | `backend/tests/unit` |
| Backend integration | pytest + FastAPI `TestClient` + PostgreSQL | Every endpoint through HTTP, business rules, SQL aggregates, migrations, concurrency, order reservations | `backend/tests/integration` |
| Frontend unit | Vitest | Zod validation, formatting, API error normalization | `frontend/src/**/*.test.ts` |
| Frontend component | Vitest + Testing Library | Pages rendered in jsdom with the API module mocked: validation, API errors, what is sent | `frontend/src/pages/__tests__` |
| Smoke | GitHub Actions | Builds the Docker images, starts the stack, seeds it and calls the API | `.github/workflows/ci.yml` |

### How integration tests stay isolated

Each test opens a connection, begins a transaction and gives the application a session bound to
it with `join_transaction_mode="create_savepoint"`. Service `commit()` calls release savepoints
inside the outer transaction, which is rolled back when the test ends. The schema is created once
per run with the real Alembic migrations (see [ADR 0007](adr/0007-integration-tests-on-real-postgresql.md)).

### Concurrency test

`test_concurrency.py` starts 8 threads with separate database sessions, waits on a barrier and
fires 8 sales of 3 units at a product with 10 units. Exactly 3 must succeed, 5 must be rejected
with `InsufficientStockError`, and the final stock must be 1. Without the row lock of
[ADR 0004](adr/0004-pessimistic-locking-for-stock-changes.md) this test fails.

## Running the tests

```bash
docker compose up -d db                                   # PostgreSQL on localhost:5432
docker compose exec db createdb -U postgres inventory_test

cd backend && uv run pytest --cov                          # backend
cd frontend && npm test                                    # frontend
make check                                                 # lint + types + all tests
```

`TEST_DATABASE_URL` selects the test database
(default `postgresql+psycopg://postgres:postgres@localhost:5432/inventory_test`).
The tests drop and recreate the `public` schema of that database, so never point it at real data.

## Business rule traceability

| Rule | Tests |
|---|---|
| BR-01 name required | `test_products_api.py::TestCreate::test_rejects_invalid_fields[name-   ]`, `validation.test.ts` |
| BR-02 unique name, case insensitive | `TestCreate::test_rejects_duplicate_name_ignoring_case`, `TestUpdate::test_rename_to_existing_name_conflicts`, `TestUpdate::test_rename_changing_only_case_is_allowed` |
| BR-03 price > 0, 2 decimals | `TestCreate::test_rejects_invalid_fields[unit_price-*]`, `validation.test.ts` |
| BR-04 opening stock >= 0 | `TestCreate::test_opening_stock_can_be_zero`, `test_rejects_invalid_fields[quantity-*]` |
| BR-05 category required | `TestCreate::test_rejects_invalid_fields[category-]` |
| BR-06 no delete with history | `TestDelete::test_cannot_delete_product_with_movements` |
| BR-07 edits revalidated | `TestUpdate::test_revalidates_fields` |
| BR-08 delete confirmation | `TestDelete::test_requires_confirmation`, `ProductsPage.test.tsx` (dialog) |
| BR-09 stock not editable | `TestUpdate::test_quantity_cannot_be_edited_directly`, `ProductsPage.test.tsx` (field disabled, not sent) |
| BR-10 existing product | `test_stock_movements_api.py::test_unknown_product_returns_404`, `TestAssistant::test_unknown_product` |
| BR-11 positive integer quantity | `test_quantity_must_be_positive_integer`, `test_parser.py::test_rejects_non_positive_quantity` |
| BR-12 valid type | `test_type_must_be_inbound_or_outbound` |
| BR-13 no overselling | `test_outbound_above_stock_is_rejected_and_stock_unchanged`, `test_outbound_can_empty_the_stock`, `test_concurrency.py`, `MovementsAndAssistant.test.tsx` |
| BR-14 atomic stock update | `test_inbound_increases_stock`, `test_outbound_decreases_stock` |
| BR-15 immutable movements | `test_movements_are_immutable` |
| BR-16 server timestamp | `test_inbound_increases_stock` |
| BR-17 price snapshot | `test_movement_keeps_the_price_at_the_time`, `test_dashboard_kpis_for_march`, `test_movements_csv_uses_price_snapshot` |
| BR-18 default 12 months | `test_dashboard_default_period_is_last_12_months`, `TestResolvePeriod` |
| BR-19 inclusive periods, time zone | `test_datetime_range_includes_the_whole_last_day_in_business_time_zone`, `test_list_filters_by_product_type_and_period`, `test_movements_report`, `test_dashboard_rejects_inverted_period` |
| BR-20 revenue from outbound | `test_dashboard_kpis_for_march`, `TestAssistant::test_sales_query` |
| BR-21 real time stock value | `test_dashboard_kpis_for_march`, `test_stock_report_formats` |
| BR-22 top products in period | `test_top_products_only_count_the_period` |
| BR-23 zero filled months | `test_dashboard_monthly_sales_and_zero_months`, `test_fill_missing_months_adds_zero_rows_across_year_boundary` |
| BR-24 case and accent insensitive | `test_parser.py::TestMovementCommands`, `TestAssistant::test_registers_movement_by_name_ignoring_case_and_accents` |
| BR-25 assistant follows API rules | `TestAssistant::test_follows_the_same_stock_rules_as_the_api` |
| BR-26 all or nothing | `test_order_reservations.py::test_one_line_without_stock_rejects_the_whole_order`, `test_an_unknown_product_rejects_the_order`, `test_lines_of_the_same_product_are_checked_together` |
| BR-27 reserved and released once | `test_reserving_the_same_order_twice_changes_the_stock_once`, `test_a_rejected_order_stays_rejected_after_a_restock`, `test_release_returns_the_stock_once` |
| BR-28 cancelling returns stock | `test_release_returns_the_stock_once`, `test_order_cancelled_message_is_answered_with_stock_released` |
| BR-29 cancelled before arrival | `test_an_order_cancelled_before_its_reservation_is_never_reserved` |

Message delivery (ack after the answer, retries, dead letter queue) is covered by
`backend/tests/unit/test_worker.py`.

## Bugs the tests caught during the 2.0 refactor

- **Modal stealing focus while typing**: the dialog re-focused its first control on every render,
  so only the first character typed reached the input. Found by `ProductsPage.test.tsx`, fixed by
  focusing only when the dialog opens.
- **Floating point in price validation**: `999.90 * 100 !== 99990` in JavaScript, so a valid price
  was rejected as "more than 2 decimals". Found by the same test; the check now runs on the text.
- **Rollback hiding the product**: an explicit `rollback()` after a rejected sale discarded more
  than the failed operation. Found by the integration tests; the request-scoped session now owns
  the rollback.
