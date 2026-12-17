# 0008. Money as `Decimal` and `NUMERIC`

**Status:** accepted

## Context

Floating point cannot represent most decimal amounts exactly (`0.1 + 0.2 != 0.3`). Summing many
prices as floats produces cents of difference in reports.

## Decision

- Store money as `NUMERIC(12, 2)` and handle it as `Decimal` in Python.
- Validate prices with at most two decimal places at the API boundary.
- Serialize money as JSON numbers (what clients expect) only at the edge.

## Consequences

- Totals in the dashboard, reports and PDF are exact.
- The frontend only formats values; it never sums money that is shown as a total, except for a
  summary of rows already returned by the API.
