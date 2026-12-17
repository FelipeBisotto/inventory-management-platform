from typing import Annotated, Any

from fastapi import APIRouter, Query, Response, status

from app.api.deps import PaginationDep, SessionDep
from app.schemas.common import ErrorResponse, Page
from app.schemas.product import ProductCreate, ProductRead, ProductUpdate
from app.services.product_service import ProductService

router = APIRouter(prefix="/products", tags=["Products"])

_errors: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "Product not found"},
    409: {"model": ErrorResponse, "description": "Conflicts with existing data"},
    422: {"model": ErrorResponse, "description": "Invalid input or business rule violation"},
}


@router.post("", response_model=ProductRead, status_code=status.HTTP_201_CREATED, responses=_errors)
def create_product(data: ProductCreate, session: SessionDep) -> ProductRead:
    return ProductRead.model_validate(ProductService(session).create(data))


@router.get("", response_model=Page[ProductRead])
def list_products(
    session: SessionDep,
    page: PaginationDep,
    search: Annotated[str | None, Query(max_length=100, description="Part of the name")] = None,
    category: Annotated[str | None, Query(max_length=50)] = None,
) -> Page[ProductRead]:
    items, total = ProductService(session).list(
        limit=page.limit, offset=page.offset, search=search, category=category
    )
    return Page(
        items=[ProductRead.model_validate(p) for p in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.get("/{product_id}", response_model=ProductRead, responses=_errors)
def get_product(product_id: int, session: SessionDep) -> ProductRead:
    return ProductRead.model_validate(ProductService(session).get(product_id))


@router.patch("/{product_id}", response_model=ProductRead, responses=_errors)
def update_product(product_id: int, data: ProductUpdate, session: SessionDep) -> ProductRead:
    return ProductRead.model_validate(ProductService(session).update(product_id, data))


@router.delete("/{product_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_errors)
def delete_product(
    product_id: int,
    session: SessionDep,
    confirm: Annotated[bool, Query(description="Must be true to delete (BR-08)")] = False,
) -> Response:
    ProductService(session).delete(product_id, confirmed=confirm)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
