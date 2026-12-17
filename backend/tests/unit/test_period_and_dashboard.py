from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest

from app.core.errors import BusinessRuleError
from app.repositories.analytics_repository import MonthlySalesRow
from app.schemas.common import Period
from app.services.dashboard_service import fill_missing_months
from app.services.period import resolve_period, to_datetime_range

TZ = "America/Sao_Paulo"


class TestResolvePeriod:
    def test_defaults_to_last_n_days_until_today(self) -> None:
        period = resolve_period(None, None, tz=TZ, default_days=365)
        today = datetime.now(ZoneInfo(TZ)).date()
        assert period.end == today
        assert (period.end - period.start).days == 365

    def test_only_start_derives_end(self) -> None:
        period = resolve_period(date(2025, 1, 1), None, tz=TZ, default_days=30)
        assert period == Period(start=date(2025, 1, 1), end=date(2025, 1, 31))

    def test_only_end_derives_start(self) -> None:
        period = resolve_period(None, date(2025, 1, 31), tz=TZ, default_days=30)
        assert period.start == date(2025, 1, 1)

    def test_rejects_inverted_period(self) -> None:
        with pytest.raises(BusinessRuleError):
            resolve_period(date(2025, 2, 1), date(2025, 1, 1), tz=TZ, default_days=30)


def test_datetime_range_includes_the_whole_last_day_in_business_time_zone() -> None:
    start, end = to_datetime_range(Period(start=date(2025, 5, 1), end=date(2025, 5, 31)), TZ)
    zone = ZoneInfo(TZ)
    assert start == datetime(2025, 5, 1, tzinfo=zone)
    assert end == datetime(2025, 6, 1, tzinfo=zone)  # exclusive upper bound
    # 23:59:59.999 on the last day is inside the range.
    assert start <= datetime(2025, 5, 31, 23, 59, 59, 999999, tzinfo=zone) < end


def test_fill_missing_months_adds_zero_rows_across_year_boundary() -> None:
    rows = [MonthlySalesRow(date(2025, 1, 1), Decimal("100.00"), 4)]
    period = Period(start=date(2024, 11, 15), end=date(2025, 2, 3))

    result = fill_missing_months(rows, period)

    assert [m.month for m in result] == [
        date(2024, 11, 1),
        date(2024, 12, 1),
        date(2025, 1, 1),
        date(2025, 2, 1),
    ]
    assert [m.revenue for m in result] == [0, 0, Decimal("100.00"), 0]
    assert result[2].items_sold == 4
