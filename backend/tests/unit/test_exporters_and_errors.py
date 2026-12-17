import csv
from datetime import UTC, datetime
from decimal import Decimal
from io import StringIO

import pytest

from app.api.errors import status_for
from app.core.errors import (
    BusinessRuleError,
    CommandNotUnderstoodError,
    ConflictError,
    DomainError,
    InsufficientStockError,
    NotFoundError,
)
from app.exporters.csv_exporter import movements_to_csv, stock_to_csv
from app.exporters.pdf_exporter import format_money, stock_to_pdf
from app.models import MovementType, Product, StockMovement


def _product(**overrides: object) -> Product:
    data: dict[str, object] = {
        "id": 1,
        "name": "Notebook",
        "category": "Electronics",
        "unit_price": Decimal("4500.00"),
        "quantity": 3,
    }
    data.update(overrides)
    return Product(**data)


def test_stock_csv_has_header_and_computed_value() -> None:
    rows = list(csv.reader(StringIO(stock_to_csv([_product()]))))
    assert rows[0] == ["product_id", "name", "category", "quantity", "unit_price", "stock_value"]
    assert rows[1] == ["1", "Notebook", "Electronics", "3", "4500.00", "13500.00"]


def test_movements_csv_uses_price_snapshot() -> None:
    product = _product(unit_price=Decimal("5000.00"))
    movement = StockMovement(
        id=7,
        product_id=1,
        product=product,
        type=MovementType.OUTBOUND,
        quantity=2,
        unit_price=Decimal("4500.00"),
        occurred_at=datetime(2025, 5, 1, 12, tzinfo=UTC),
    )
    rows = list(csv.reader(StringIO(movements_to_csv([movement]))))
    assert rows[1][4:] == ["outbound", "2", "4500.00", "9000.00"]


def test_stock_pdf_is_a_valid_pdf_with_many_pages() -> None:
    products = [_product(id=i, name=f"Product {i}") for i in range(80)]
    pdf = stock_to_pdf(products, currency="BRL", generated_at=datetime.now(UTC))
    assert pdf.startswith(b"%PDF")
    assert pdf.count(b"/Type /Page\n") >= 2


def test_format_money() -> None:
    assert format_money(Decimal("1234567.5"), "BRL") == "BRL 1,234,567.50"


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (NotFoundError("x"), 404),
        (ConflictError("x"), 409),
        (BusinessRuleError("x"), 422),
        (InsufficientStockError("x"), 422),
        (CommandNotUnderstoodError("x"), 422),
        (DomainError("x"), 400),
    ],
)
def test_domain_errors_map_to_http_status(error: DomainError, status: int) -> None:
    assert status_for(error) == status
