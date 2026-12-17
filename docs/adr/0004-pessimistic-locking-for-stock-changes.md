# 0004. Pessimistic row locking for stock changes

**Status:** accepted

## Context

Registering an outbound movement reads the stock, checks it and writes the new value. With two
concurrent requests for the last units, both can read the same value, both pass the check and the
stock goes negative (or, with the database check constraint, one request fails with a `500`).

## Options

1. **Atomic conditional update**: `UPDATE ... SET quantity = quantity - n WHERE quantity >= n`.
   Very fast, but the error message cannot say how many units are available without a second query.
2. **Optimistic locking** with a version column and retries.
3. **Pessimistic locking**: `SELECT ... FOR UPDATE` on the product row.

## Decision

Option 3. The service loads the product with `FOR UPDATE`, checks the rule, updates the stock and
inserts the movement in one transaction. The lock only covers one product row and is held for a
few milliseconds. The database check constraint (`quantity >= 0`) stays as a last line of defense.

## Consequences

- Concurrent requests on the same product are serialized; different products do not block each
  other.
- The rejected request gets a clear `422 insufficient_stock` with the available quantity.
- `tests/integration/test_concurrency.py` starts 8 sales of 3 units at once on a product with 10
  units and asserts that exactly 3 succeed and 1 unit remains.
