"""Two clients selling the last units at the same moment must not drive the stock negative.

This test uses real, committed transactions (not the rollback fixture) because the point is
to exercise row locking between separate database connections.
"""

import threading
from decimal import Decimal

import pytest
from sqlalchemy import delete

from app.core.errors import InsufficientStockError
from app.db.session import SessionLocal
from app.models import MovementType, Product, StockMovement
from app.schemas.stock_movement import StockMovementCreate
from app.services.inventory_service import InventoryService

pytestmark = pytest.mark.integration


@pytest.fixture
def product_id(_migrated_database: None):  # type: ignore[no-untyped-def]
    with SessionLocal() as session:
        product = Product(name="Last units", category="Test", unit_price=Decimal(10), quantity=10)
        session.add(product)
        session.commit()
        product_id = product.id
    yield product_id
    with SessionLocal() as session:
        session.execute(delete(StockMovement).where(StockMovement.product_id == product_id))
        session.execute(delete(Product).where(Product.id == product_id))
        session.commit()


def test_concurrent_outbound_movements_never_oversell(product_id: int) -> None:
    workers = 8
    barrier = threading.Barrier(workers)
    results: list[str] = []
    lock = threading.Lock()

    def sell() -> None:
        with SessionLocal() as session:
            barrier.wait()  # start all requests at the same time
            try:
                InventoryService(session).register_movement(
                    StockMovementCreate(
                        product_id=product_id, type=MovementType.OUTBOUND, quantity=3
                    )
                )
                outcome = "sold"
            except InsufficientStockError:
                outcome = "rejected"
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=sell) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    with SessionLocal() as session:
        stock = session.get(Product, product_id).quantity  # type: ignore[union-attr]

    # 10 units, 3 per sale: exactly 3 sales succeed and 1 unit remains.
    assert results.count("sold") == 3
    assert results.count("rejected") == workers - 3
    assert stock == 1
