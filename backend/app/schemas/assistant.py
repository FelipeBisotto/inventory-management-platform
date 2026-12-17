from datetime import date
from typing import Annotated, Literal

from pydantic import Field

from app.models.stock_movement import MovementType
from app.schemas.common import ApiModel, Money, TrimmedStr


class AssistantRequest(ApiModel):
    command: Annotated[TrimmedStr, Field(min_length=1, max_length=300)] = Field(
        examples=["register outbound of 3 Notebook", "sales from 2025-04-01 to 2025-04-30"]
    )


class RegisterMovementIntent(ApiModel):
    action: Literal["register_movement"] = "register_movement"
    type: MovementType
    quantity: int
    product_name: str


class SalesQueryIntent(ApiModel):
    action: Literal["sales_query"] = "sales_query"
    start: date
    end: date
    label: str  # human readable period, e.g. "in April 2025"


Intent = RegisterMovementIntent | SalesQueryIntent


class AssistantResponse(ApiModel):
    action: Literal["register_movement", "sales_query"]
    message: str
    # register_movement
    movement_id: int | None = None
    product_name: str | None = None
    movement_type: MovementType | None = None
    quantity: int | None = None
    stock_after: int | None = None
    # sales_query
    start: date | None = None
    end: date | None = None
    revenue: Money | None = None
    items_sold: int | None = None
