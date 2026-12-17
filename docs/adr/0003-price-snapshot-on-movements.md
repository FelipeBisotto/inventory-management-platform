# 0003. Store the unit price on each movement

**Status:** accepted

## Context

Revenue was computed by joining movements with the product's *current* price. After a price
change, every past sale changed value and last year's revenue changed with it.

## Decision

Each movement stores `unit_price`, copied from the product when the movement is registered
(BR-17). Revenue is `sum(quantity * movement.unit_price)` over outbound movements (BR-20). Stock
value, on the other hand, intentionally uses the current price (BR-21).

## Consequences

- Historical reports are stable.
- One extra column per movement.
- The movement history can show the value of each sale, which the UI now does.
