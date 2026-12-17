from collections.abc import Iterable, Sequence

from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.models import Product, StockMovement


class ProductRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, product: Product) -> Product:
        self.session.add(product)
        self.session.flush()
        return product

    def get(self, product_id: int) -> Product | None:
        return self.session.get(Product, product_id)

    def get_for_update(self, product_id: int) -> Product | None:
        """Loads the product with a row lock (SELECT ... FOR UPDATE).

        Concurrent movements on the same product are serialized, so two simultaneous outbound
        movements cannot both pass the stock check and leave the stock negative (BR-13).
        """
        stmt = select(Product).where(Product.id == product_id).with_for_update()
        return self.session.scalars(stmt).one_or_none()

    def get_many_for_update(self, product_ids: Iterable[int]) -> dict[int, Product]:
        """Locks several products at once, always in id order.

        A fixed lock order means two orders touching the same products wait for each other
        instead of deadlocking.
        """
        stmt = (
            select(Product)
            .where(Product.id.in_(set(product_ids)))
            .order_by(Product.id)
            .with_for_update()
        )
        return {product.id: product for product in self.session.scalars(stmt)}

    def find_by_name(self, name: str, *, accent_insensitive: bool = False) -> Product | None:
        column = func.lower(Product.name)
        value = func.lower(name)
        if accent_insensitive:
            column, value = func.unaccent(column), func.unaccent(value)
        return self.session.scalars(select(Product).where(column == value)).first()

    def name_taken(self, name: str, *, exclude_id: int | None = None) -> bool:
        conditions = [func.lower(Product.name) == name.lower()]
        if exclude_id is not None:
            conditions.append(Product.id != exclude_id)
        return bool(self.session.scalar(select(exists().where(*conditions))))

    def list(
        self, *, limit: int, offset: int, search: str | None = None, category: str | None = None
    ) -> tuple[Sequence[Product], int]:
        stmt = select(Product)
        if search:
            pattern = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            stmt = stmt.where(Product.name.ilike(f"%{pattern}%", escape="\\"))
        if category:
            stmt = stmt.where(func.lower(Product.category) == category.lower())

        total = self.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.session.scalars(
            stmt.order_by(func.lower(Product.name)).limit(limit).offset(offset)
        ).all()
        return items, total

    def has_movements(self, product_id: int) -> bool:
        stmt = select(exists().where(StockMovement.product_id == product_id))
        return bool(self.session.scalar(stmt))

    def delete(self, product: Product) -> None:
        self.session.delete(product)
        self.session.flush()
