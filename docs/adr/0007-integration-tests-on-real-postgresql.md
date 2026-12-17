# 0007. Integration tests on a real PostgreSQL

**Status:** accepted

## Context

The application relies on PostgreSQL features: row locks, a functional unique index, `unaccent`,
`date_trunc` with time zones and check constraints. SQLite or mocks would not exercise any of
them. The first version mocked the database in unit tests and depended on leftover data in
integration tests.

## Decision

- Integration tests run against PostgreSQL (`TEST_DATABASE_URL`; a service container in CI).
- The schema is created by running the real Alembic migrations once per test session.
- Each test runs inside a transaction that is rolled back at the end. The session joins it with
  `join_transaction_mode="create_savepoint"`, so the services' own `commit()` calls work normally.
- The concurrency test is the exception: it needs real commits between connections and cleans up
  after itself.

## Consequences

- Tests are isolated and order independent, and the backend suite runs in about 3 seconds.
- A local PostgreSQL is required (`docker compose up -d db`).
- Migrations are exercised on every run; CI also runs `alembic check` to catch models that drift
  from the migrations.
