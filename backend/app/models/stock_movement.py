from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

if TYPE_CHECKING:
    from app.models.product import Product


class MovementType(StrEnum):
    INBOUND = "inbound"  # restock / purchase
    OUTBOUND = "outbound"  # sale


class StockMovement(Base):
    """An immutable entry in a product's stock ledger (BR-15)."""

    __tablename__ = "stock_movements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    type: Mapped[MovementType] = mapped_column(
        Enum(MovementType, name="movement_type", values_callable=lambda e: [m.value for m in e]),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    # BR-17: price snapshot, so revenue reports do not change when the product price changes.
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    product: Mapped["Product"] = relationship(back_populates="movements")

    __table_args__ = (
        CheckConstraint("quantity > 0", name="ck_stock_movements_quantity_positive"),
        CheckConstraint("unit_price > 0", name="ck_stock_movements_unit_price_positive"),
        Index("ix_stock_movements_occurred_at", "occurred_at"),
        Index("ix_stock_movements_product_id_occurred_at", "product_id", "occurred_at"),
    )

    @property
    def product_name(self) -> str:
        return self.product.name

    @property
    def total_value(self) -> Decimal:
        return self.unit_price * self.quantity
