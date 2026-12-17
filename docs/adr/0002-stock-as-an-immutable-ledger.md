# 0002. Stock as an immutable ledger of movements

**Status:** accepted

## Context

If the stock quantity can be edited directly, the history no longer explains the current number,
and nobody can audit where units went. The first version allowed editing the quantity in the
product form.

## Decision

- A product's quantity is set once at creation (opening stock) and afterwards only changes
  through `inbound` and `outbound` movements (BR-09).
- Movements cannot be updated or deleted (BR-15). A mistake is corrected with a compensating
  movement.
- Products with movements cannot be deleted (BR-06), enforced by the service and by an
  `ON DELETE RESTRICT` foreign key.
- The product keeps a denormalized `quantity` column, updated in the same transaction as the
  movement, so reads stay cheap.

## Consequences

- Current stock = opening stock + inbound - outbound, always. The seed script and tests rely on
  this invariant.
- Corrections leave a trace, which is what an audit needs.
- The `PATCH /products/{id}` endpoint rejects `quantity` with `422`, so clients learn the rule
  instead of having the field silently ignored.
