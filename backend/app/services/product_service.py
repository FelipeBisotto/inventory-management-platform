import logging
from collections.abc import Sequence

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import BusinessRuleError, ConflictError, NotFoundError
from app.models import Product
from app.repositories.product_repository import ProductRepository
from app.schemas.product import ProductCreate, ProductUpdate

logger = logging.getLogger(__name__)


class ProductService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.products = ProductRepository(session)

    def create(self, data: ProductCreate) -> Product:
        # BR-02: the database index enforces uniqueness; this check gives a clear error message.
        if self.products.name_taken(data.name):
            raise ConflictError(f"A product named '{data.name}' already exists.")

        product = Product(**data.model_dump())
        try:
            self.products.add(product)
            self.session.commit()
        except IntegrityError as exc:  # concurrent insert with the same name
            self.session.rollback()
            raise ConflictError(f"A product named '{data.name}' already exists.") from exc

        logger.info("product created", extra={"product_id": product.id})
        return product

    def get(self, product_id: int) -> Product:
        product = self.products.get(product_id)
        if product is None:
            raise NotFoundError(f"Product {product_id} not found.")
        return product

    def list(
        self, *, limit: int, offset: int, search: str | None = None, category: str | None = None
    ) -> tuple[Sequence[Product], int]:
        return self.products.list(limit=limit, offset=offset, search=search, category=category)

    def update(self, product_id: int, data: ProductUpdate) -> Product:
        product = self.get(product_id)
        # BR-07: the update schema applies the same validation as creation.
        changes = data.model_dump(exclude_unset=True, exclude_none=True)

        new_name = changes.get("name")
        if new_name and self.products.name_taken(new_name, exclude_id=product_id):
            raise ConflictError(f"A product named '{new_name}' already exists.")

        for field, value in changes.items():
            setattr(product, field, value)
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError(f"A product named '{new_name}' already exists.") from exc

        logger.info("product updated", extra={"product_id": product_id, "fields": list(changes)})
        return product

    def delete(self, product_id: int, *, confirmed: bool) -> None:
        # BR-08: deletion must be explicitly confirmed by the user.
        if not confirmed:
            raise BusinessRuleError("Deletion must be confirmed with confirm=true.")

        product = self.get(product_id)
        # BR-06: products with stock history cannot be deleted, to keep the ledger auditable.
        if self.products.has_movements(product_id):
            raise ConflictError(
                "This product has stock movements and cannot be deleted. "
                "Its history is kept for auditing."
            )

        self.products.delete(product)
        self.session.commit()
        logger.info("product deleted", extra={"product_id": product_id})
