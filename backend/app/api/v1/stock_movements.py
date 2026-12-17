from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import PaginationDep, SessionDep, SettingsDep
from app.core.errors import BusinessRuleError
from app.models import MovementType
from app.schemas.common import ErrorResponse, Page
from app.schemas.stock_movement import StockMovementCreate, StockMovementRead
from app.services.inventory_service import InventoryService
from app.services.period import end_of_day_exclusive, start_of_day

router = APIRouter(prefix="/stock-movements", tags=["Stock movements"])


@router.post(
    "",
    response_model=StockMovementRead,
    status_code=status.HTTP_201_CREATED,
    responses={
        404: {"model": ErrorResponse, "description": "Product not found"},
        422: {"model": ErrorResponse, "description": "Invalid input or insufficient stock"},
    },
)
def register_movement(data: StockMovementCreate, session: SessionDep) -> StockMovementRead:
    """Registers an inbound or outbound movement and updates the product stock atomically.

    Movements are immutable: there is no update or delete endpoint (BR-15).
    """
    return StockMovementRead.model_validate(InventoryService(session).register_movement(data))


@router.get("", response_model=Page[StockMovementRead])
def list_movements(
    session: SessionDep,
    settings: SettingsDep,
    page: PaginationDep,
    product_id: int | None = None,
    type: Annotated[MovementType | None, Query()] = None,
    start: Annotated[date | None, Query(description="First day (inclusive)")] = None,
    end: Annotated[date | None, Query(description="Last day (inclusive)")] = None,
) -> Page[StockMovementRead]:
    tz = settings.business_timezone
    if start and end and start > end:
        raise BusinessRuleError("The start date must be on or before the end date.")
    items, total = InventoryService(session).list_movements(
        limit=page.limit,
        offset=page.offset,
        product_id=product_id,
        movement_type=type,
        start=start_of_day(start, tz) if start else None,
        end=end_of_day_exclusive(end, tz) if end else None,
    )
    return Page(
        items=[StockMovementRead.model_validate(m) for m in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )
