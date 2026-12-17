from datetime import date

import pytest

from app.core.errors import CommandNotUnderstoodError
from app.models import MovementType
from app.schemas.assistant import RegisterMovementIntent, SalesQueryIntent
from app.services.agent.parser import RuleBasedInterpreter, normalize

TODAY = date(2025, 5, 15)  # a Thursday
interpreter = RuleBasedInterpreter()


def parse(command: str) -> RegisterMovementIntent | SalesQueryIntent:
    return interpreter.interpret(command, today=TODAY)


class TestMovementCommands:
    @pytest.mark.parametrize(
        ("command", "movement_type", "quantity", "product"),
        [
            ("register inbound of 10 Notebook", MovementType.INBOUND, 10, "notebook"),
            ("Register an outbound of 3 Monitor 27", MovementType.OUTBOUND, 3, "monitor 27"),
            ("restock 25 units of A4 Paper", MovementType.INBOUND, 25, "a4 paper"),
            ("sell 2 x Office Chair", MovementType.OUTBOUND, 2, "office chair"),
            ("SELL 1 wireless mouse today", MovementType.OUTBOUND, 1, "wireless mouse"),
            ("receive 4 Café Especial", MovementType.INBOUND, 4, "cafe especial"),
        ],
    )
    def test_extracts_type_quantity_and_product(
        self, command: str, movement_type: MovementType, quantity: int, product: str
    ) -> None:
        intent = parse(command)
        assert intent == RegisterMovementIntent(
            type=movement_type, quantity=quantity, product_name=product
        )

    @pytest.mark.parametrize("command", ["sell 0 notebook", "register outbound of -2 notebook"])
    def test_rejects_non_positive_quantity(self, command: str) -> None:
        with pytest.raises(CommandNotUnderstoodError, match="above zero"):
            parse(command)


class TestSalesQueries:
    @pytest.mark.parametrize(
        ("command", "start", "end"),
        [
            ("sales from 2025-04-01 to 2025-04-30", date(2025, 4, 1), date(2025, 4, 30)),
            ("sales from 01/04/2025 until 10/04/2025", date(2025, 4, 1), date(2025, 4, 10)),
            ("how much was sold on 2025-05-02", date(2025, 5, 2), date(2025, 5, 2)),
            ("sales in April 2025", date(2025, 4, 1), date(2025, 4, 30)),
            ("sales in feb 2024", date(2024, 2, 1), date(2024, 2, 29)),
            ("revenue in 2024", date(2024, 1, 1), date(2024, 12, 31)),
            ("sales in the last 7 days", date(2025, 5, 9), date(2025, 5, 15)),
            ("sales today", TODAY, TODAY),
            ("sales yesterday", date(2025, 5, 14), date(2025, 5, 14)),
            ("sales this week", date(2025, 5, 12), TODAY),
            ("sales last week", date(2025, 5, 5), date(2025, 5, 11)),
            ("sales this month", date(2025, 5, 1), TODAY),
            ("sales last month", date(2025, 4, 1), date(2025, 4, 30)),
            ("sales this year", date(2025, 1, 1), TODAY),
            ("sales last year", date(2024, 1, 1), date(2024, 12, 31)),
        ],
    )
    def test_resolves_period(self, command: str, start: date, end: date) -> None:
        intent = parse(command)
        assert isinstance(intent, SalesQueryIntent)
        assert (intent.start, intent.end) == (start, end)

    def test_last_month_in_january_goes_to_previous_year(self) -> None:
        intent = interpreter.interpret("sales last month", today=date(2025, 1, 10))
        assert isinstance(intent, SalesQueryIntent)
        assert (intent.start, intent.end) == (date(2024, 12, 1), date(2024, 12, 31))

    @pytest.mark.parametrize(
        ("command", "error"),
        [
            ("sales", "which period"),
            ("sales from 2025-05-10 to 2025-05-01", "on or before"),
            ("sales on 2025-02-30", "not a valid date"),
            ("sales in Smarch 2025", "not a month"),
        ],
    )
    def test_rejects_invalid_periods(self, command: str, error: str) -> None:
        with pytest.raises(CommandNotUnderstoodError, match=error):
            parse(command)


def test_unknown_command_lists_examples() -> None:
    with pytest.raises(CommandNotUnderstoodError, match="sales this month"):
        parse("delete everything")


def test_normalize_removes_accents_case_and_extra_spaces() -> None:
    assert normalize("  Movimentação   SAÍDA ") == "movimentacao saida"
