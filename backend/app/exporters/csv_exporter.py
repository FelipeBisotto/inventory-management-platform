import csv
from collections.abc import Sequence
from io import StringIO

from app.models import Product, StockMovement


def _write(header: list[str], rows: list[list[object]]) -> str:
    buffer = StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue()


def stock_to_csv(products: Sequence[Product]) -> str:
    return _write(
        ["product_id", "name", "category", "quantity", "unit_price", "stock_value"],
        [
            [p.id, p.name, p.category, p.quantity, f"{p.unit_price:.2f}", f"{p.stock_value:.2f}"]
            for p in products
        ],
    )


def movements_to_csv(movements: Sequence[StockMovement]) -> str:
    return _write(
        [
            "movement_id",
            "occurred_at",
            "product_id",
            "product",
            "type",
            "quantity",
            "unit_price",
            "total_value",
        ],
        [
            [
                m.id,
                m.occurred_at.isoformat(),
                m.product_id,
                m.product_name,
                m.type.value,
                m.quantity,
                f"{m.unit_price:.2f}",
                f"{m.total_value:.2f}",
            ]
            for m in movements
        ],
    )
