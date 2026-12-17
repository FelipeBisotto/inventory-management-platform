"""Loads demo data: a product catalog and 12 months of consistent stock history.

Usage:
    python -m app.scripts.seed            # only seeds an empty database
    python -m app.scripts.seed --reset    # wipes products and movements first

The generated history always respects the business rules: stock never goes negative and each
product's final quantity equals its opening stock plus inbound minus outbound movements.
"""

import argparse
import logging
import random
from datetime import datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.session import SessionLocal
from app.models import MovementType, Product, StockMovement

logger = logging.getLogger(__name__)

CATALOG = [
    ('Monitor 27"', "27-inch Full HD LED monitor", "Electronics", "1200.00", 40),
    ("Notebook Pro 14", "14-inch notebook, 16 GB RAM, 512 GB SSD", "Electronics", "4500.00", 25),
    ("Desktop Workstation", "Ryzen 7 desktop with RTX 3060", "Electronics", "7500.00", 10),
    ("Wireless Printer", "Multifunction wireless printer", "Electronics", "850.00", 15),
    ("Mechanical Keyboard", "RGB mechanical keyboard, brown switches", "Peripherals", "450.00", 60),
    ("Wireless Mouse", "Ergonomic wireless mouse", "Peripherals", "120.00", 80),
    ("USB-C Hub", "7-in-1 USB-C hub with HDMI", "Peripherals", "220.00", 50),
    ("Office Chair", "Ergonomic office chair with lumbar support", "Furniture", "1350.00", 12),
    ("Standing Desk", "Electric height adjustable desk", "Furniture", "2900.00", 6),
    ("Black Pen (box of 50)", "Ballpoint pen, black ink, 1.0 mm", "Office Supplies", "45.00", 100),
    ("Blue Pen (box of 50)", "Ballpoint pen, blue ink, 1.0 mm", "Office Supplies", "45.00", 100),
    ("A4 Paper (500 sheets)", "75 g/m2 A4 copy paper", "Office Supplies", "32.90", 200),
]


def seed(session: Session, *, months: int = 12, rng: random.Random | None = None) -> int:
    rng = rng or random.Random(42)  # noqa: S311 - deterministic demo data, not security
    tz = ZoneInfo(get_settings().business_timezone)
    now = datetime.now(tz)
    first_day = (now - timedelta(days=30 * months)).date()

    created = 0
    for name, description, category, price, opening in CATALOG:
        product = Product(
            name=name,
            description=description,
            category=category,
            unit_price=Decimal(price),
            quantity=opening,
        )
        session.add(product)
        session.flush()

        day = first_day
        while day < now.date():
            day += timedelta(days=rng.randint(3, 12))
            occurred_at = datetime.combine(day, time(rng.randint(8, 18), rng.randint(0, 59)), tz)
            if occurred_at > now:
                break
            # Restock when stock is low, otherwise sell a few units.
            low_stock = product.quantity < max(5, opening // 4)
            if low_stock:
                movement_type, quantity = (
                    MovementType.INBOUND,
                    rng.randint(opening // 2 + 1, opening),
                )
                product.quantity += quantity
            else:
                movement_type = MovementType.OUTBOUND
                quantity = rng.randint(1, max(1, min(product.quantity, opening // 3)))
                product.quantity -= quantity
            session.add(
                StockMovement(
                    product_id=product.id,
                    type=movement_type,
                    quantity=quantity,
                    unit_price=product.unit_price,
                    occurred_at=occurred_at,
                )
            )
        created += 1

    session.commit()
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="delete existing data first")
    args = parser.parse_args()

    settings = get_settings()
    configure_logging(settings.log_level, as_json=False)

    with SessionLocal() as session:
        if args.reset:
            session.execute(delete(StockMovement))
            session.execute(delete(Product))
            session.commit()
        if session.scalar(select(func.count(Product.id))):
            logger.info("database already has products, skipping seed (use --reset)")
            return
        count = seed(session)
        logger.info("seeded %s products with stock history", count)


if __name__ == "__main__":
    main()
