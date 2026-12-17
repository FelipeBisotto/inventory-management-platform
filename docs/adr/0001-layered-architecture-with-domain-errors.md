# 0001. Layered backend with domain errors

**Status:** accepted

## Context

In the first version, routers caught `ValueError` and turned every failure into `400`, services
sometimes raised `HTTPException`, and the assistant reached into repositories directly. A missing
product and a duplicated name looked the same to the client, and business rules could be
bypassed by the assistant.

## Decision

- Split the backend into routers (HTTP), services (rules and transactions) and repositories (SQL).
- Services raise typed domain errors (`NotFoundError`, `ConflictError`, `BusinessRuleError`,
  `InsufficientStockError`, `CommandNotUnderstoodError`).
- One set of exception handlers maps them to `404`, `409` and `422` with a single JSON shape.
- The assistant only calls services.

## Consequences

- Clients can react to `error.code` and show `error.message` directly.
- Rules are tested once, at the service and API level, and apply to every entry point.
- More files than a flat structure; worth it as soon as there is more than one entry point.
