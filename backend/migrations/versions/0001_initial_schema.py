"""Initial schema: products and the stock movement ledger.

Revision ID: 0001
Revises:
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

movement_type = sa.Enum("inbound", "outbound", name="movement_type")


def upgrade() -> None:
    # Accent-insensitive product lookup for the assistant ("cafe" finds "Café").
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")

    op.create_table(
        "products",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity >= 0", name="ck_products_quantity_non_negative"),
        sa.CheckConstraint("unit_price > 0", name="ck_products_unit_price_positive"),
    )
    op.create_index(
        "uq_products_name_lower", "products", [sa.literal_column("lower(name)")], unique=True
    )

    op.create_table(
        "stock_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "product_id",
            sa.Integer(),
            sa.ForeignKey("products.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("type", movement_type, nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="ck_stock_movements_quantity_positive"),
        sa.CheckConstraint("unit_price > 0", name="ck_stock_movements_unit_price_positive"),
    )
    op.create_index("ix_stock_movements_occurred_at", "stock_movements", ["occurred_at"])
    op.create_index(
        "ix_stock_movements_product_id_occurred_at",
        "stock_movements",
        ["product_id", "occurred_at"],
    )


def downgrade() -> None:
    op.drop_table("stock_movements")
    movement_type.drop(op.get_bind(), checkfirst=True)
    op.drop_index("uq_products_name_lower", table_name="products")
    op.drop_table("products")
