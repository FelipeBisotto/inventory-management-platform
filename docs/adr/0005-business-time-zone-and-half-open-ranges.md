# 0005. Business time zone and half-open date ranges

**Status:** accepted

## Context

The first version filtered periods with `BETWEEN start AND end 23:59:59.999999` on naive
datetimes and grouped months in UTC. A sale at 23:30 on March 31 in Sao Paulo is already April 1
in UTC, so it was counted in the wrong month, and the date "today" depended on the server clock.

## Decision

- Store timestamps as `timestamptz`.
- Interpret every user facing date in a configurable business time zone
  (`BUSINESS_TIMEZONE`, default `America/Sao_Paulo`).
- Convert an inclusive period `[start, end]` into the half-open range
  `[start 00:00, (end + 1 day) 00:00)` in that time zone.
- Group months with `date_trunc('month', occurred_at AT TIME ZONE <tz>)`.

## Consequences

- Day and month boundaries match what the business sees on the calendar.
- Tests cover movements at 23:30 and 00:30 around a month boundary.
- The API exchanges calendar dates (`YYYY-MM-DD`) and ISO timestamps; the UI formats them with
  the user's locale.
