from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.errors import BusinessRuleError
from app.schemas.common import Period


def today(tz: str) -> date:
    return datetime.now(ZoneInfo(tz)).date()


def resolve_period(start: date | None, end: date | None, *, tz: str, default_days: int) -> Period:
    """BR-18: when the client gives no period, use the last `default_days` days up to today.

    When only one end is given, the other one is derived from the default window.
    """
    if end is None:
        end = today(tz) if start is None else start + timedelta(days=default_days)
    if start is None:
        start = end - timedelta(days=default_days)
    if start > end:
        raise BusinessRuleError("The start date must be on or before the end date.")
    return Period(start=start, end=end)


def start_of_day(day: date, tz: str) -> datetime:
    return datetime.combine(day, time.min, tzinfo=ZoneInfo(tz))


def end_of_day_exclusive(day: date, tz: str) -> datetime:
    return start_of_day(day + timedelta(days=1), tz)


def to_datetime_range(period: Period, tz: str) -> tuple[datetime, datetime]:
    """Turns an inclusive date period into a half-open [start, end) timestamp range.

    BR-19: the whole last day is included. Using `< next midnight` instead of `<= 23:59:59`
    avoids losing movements recorded in the last second of the day.
    """
    return start_of_day(period.start, tz), end_of_day_exclusive(period.end, tz)
