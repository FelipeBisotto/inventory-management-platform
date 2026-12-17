"""Deterministic natural language parser for the inventory assistant.

It turns short English commands into typed intents. Being rule based, it is predictable, needs no
external service and is fully unit tested. `CommandInterpreter` is the seam where an LLM based
interpreter can be plugged in without touching the execution logic.

Supported commands (case and accent insensitive):

    register inbound of 10 Notebook          restock 10 notebook
    register outbound of 3 Monitor 27        sell 3 monitor 27
    sales today | yesterday | this week | last week | this month | last month | this year
    sales in April 2025 | sales in 2025 | sales in the last 30 days
    sales on 2025-05-15 | sales on 15/05/2025
    sales from 2025-04-01 to 2025-04-30
"""

import calendar
import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Protocol

from app.core.errors import CommandNotUnderstoodError
from app.models import MovementType
from app.schemas.assistant import Intent, RegisterMovementIntent, SalesQueryIntent

EXAMPLES = (
    "register inbound of 10 Notebook",
    "sell 3 Monitor 27",
    "sales this month",
    "sales in April 2025",
    "sales from 2025-04-01 to 2025-04-30",
)

_INBOUND_WORDS = {"inbound", "in", "restock", "receive", "entry", "purchase"}
_OUTBOUND_WORDS = {"outbound", "out", "sell", "sale", "exit"}

_MOVEMENT = re.compile(
    r"^(?:register|record|add)?\s*(?:an?\s+)?"
    r"(?P<type>" + "|".join(sorted(_INBOUND_WORDS | _OUTBOUND_WORDS, key=len, reverse=True)) + r")"
    r"\s+(?:of\s+)?(?P<qty>-?\d+)\s+(?:units?\s+(?:of\s+)?|x\s+)?(?P<product>.+?)"
    r"(?:\s+today)?$"
)
_SALES_KEYWORDS = re.compile(r"\b(sales|sold|revenue)\b")
_DATE = r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})"
_RANGE = re.compile(rf"\bfrom\s+{_DATE}\s+(?:to|until|through)\s+{_DATE}\b")
_SINGLE_DAY = re.compile(rf"\bon\s+{_DATE}\b")
_MONTH_YEAR = re.compile(r"\bin\s+([a-z]+)\s+(\d{4})\b")
_YEAR = re.compile(r"\bin\s+(\d{4})\b")
_LAST_N_DAYS = re.compile(r"\b(?:in\s+the\s+)?last\s+(\d{1,3})\s+days?\b")
_MONTHS = {name.lower(): i for i, name in enumerate(calendar.month_name) if name}
_MONTHS.update({name.lower(): i for i, name in enumerate(calendar.month_abbr) if name})


class CommandInterpreter(Protocol):
    def interpret(self, command: str, *, today: date) -> Intent: ...


def normalize(text: str) -> str:
    """Lower case, accents removed and whitespace collapsed."""
    decomposed = unicodedata.normalize("NFKD", text)
    without_accents = "".join(c for c in decomposed if not unicodedata.combining(c))
    return " ".join(without_accents.lower().split())


def _parse_date(value: str) -> date:
    fmt = "%Y-%m-%d" if "-" in value else "%d/%m/%Y"
    try:
        return datetime.strptime(value, fmt).date()
    except ValueError as exc:
        raise CommandNotUnderstoodError(f"'{value}' is not a valid date.") from exc


def _month_range(year: int, month: int) -> tuple[date, date]:
    return date(year, month, 1), date(year, month, calendar.monthrange(year, month)[1])


def _previous_month(day: date) -> tuple[int, int]:
    return (day.year - 1, 12) if day.month == 1 else (day.year, day.month - 1)


def _parse_period(text: str, today: date) -> tuple[date, date, str]:
    if match := _RANGE.search(text):
        start, end = _parse_date(match[1]), _parse_date(match[2])
        if start > end:
            raise CommandNotUnderstoodError("The start date must be on or before the end date.")
        return start, end, f"from {start.isoformat()} to {end.isoformat()}"
    if match := _SINGLE_DAY.search(text):
        day = _parse_date(match[1])
        return day, day, f"on {day.isoformat()}"
    if match := _LAST_N_DAYS.search(text):
        days = int(match[1])
        if days < 1:
            raise CommandNotUnderstoodError("The number of days must be at least 1.")
        return today - timedelta(days=days - 1), today, f"in the last {days} days"
    if match := _MONTH_YEAR.search(text):
        month = _MONTHS.get(match[1])
        if month is None:
            raise CommandNotUnderstoodError(f"'{match[1]}' is not a month name.")
        start, end = _month_range(int(match[2]), month)
        return start, end, f"in {calendar.month_name[month]} {match[2]}"
    if match := _YEAR.search(text):
        year = int(match[1])
        return date(year, 1, 1), date(year, 12, 31), f"in {year}"

    relative: dict[str, tuple[date, date]] = {
        "today": (today, today),
        "yesterday": (today - timedelta(days=1), today - timedelta(days=1)),
        "this week": (today - timedelta(days=today.weekday()), today),
        "last week": (
            today - timedelta(days=today.weekday() + 7),
            today - timedelta(days=today.weekday() + 1),
        ),
        "this month": (today.replace(day=1), today),
        "last month": _month_range(*_previous_month(today)),
        "this year": (date(today.year, 1, 1), today),
        "last year": (date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)),
    }
    for phrase, (start, end) in relative.items():
        if re.search(rf"\b{phrase}\b", text):
            return start, end, phrase

    raise CommandNotUnderstoodError(
        "Tell me which period to check, e.g. 'sales this month' or "
        "'sales from 2025-04-01 to 2025-04-30'."
    )


class RuleBasedInterpreter:
    def interpret(self, command: str, *, today: date) -> Intent:
        text = normalize(command)

        if match := _MOVEMENT.match(text):
            quantity = int(match["qty"])
            if quantity <= 0:
                raise CommandNotUnderstoodError("The quantity must be a whole number above zero.")
            movement_type = (
                MovementType.INBOUND if match["type"] in _INBOUND_WORDS else MovementType.OUTBOUND
            )
            return RegisterMovementIntent(
                type=movement_type, quantity=quantity, product_name=match["product"].strip()
            )

        if _SALES_KEYWORDS.search(text):
            start, end, label = _parse_period(text, today)
            return SalesQueryIntent(start=start, end=end, label=label)

        raise CommandNotUnderstoodError(
            "Sorry, I did not understand. Try: " + "; ".join(f"'{e}'" for e in EXAMPLES) + "."
        )
