# Architecture decision records

Short records of the decisions that shape the system: the context, the decision, and what it costs.

A new decision gets the next number; a reversed one is marked as superseded, never deleted. All
records below are accepted.

| # | Decision |
|---|---|
| [0001](0001-layered-architecture-with-domain-errors.md) | Layered backend with domain errors |
| [0002](0002-stock-as-an-immutable-ledger.md) | Stock as an immutable ledger of movements |
| [0003](0003-price-snapshot-on-movements.md) | Store the unit price on each movement |
| [0004](0004-pessimistic-locking-for-stock-changes.md) | Pessimistic row locking for stock changes |
| [0005](0005-business-time-zone-and-half-open-ranges.md) | Business time zone and half-open date ranges |
| [0006](0006-rule-based-assistant-behind-an-interface.md) | Rule based assistant behind an interpreter interface |
| [0007](0007-integration-tests-on-real-postgresql.md) | Integration tests on a real PostgreSQL |
| [0008](0008-money-as-decimal.md) | Money as `Decimal` and `NUMERIC` |
| [0009](0009-inventory-worker-inside-the-monolith.md) | Inventory worker inside the monolith, idempotent on the order id |
