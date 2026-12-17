from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import ConfigDict, Field

from app.schemas.common import ApiModel, Money, TrimmedStr

# BR-01 / BR-05: name and category are required (blank strings are rejected after trimming).
ProductName = Annotated[TrimmedStr, Field(min_length=2, max_length=100)]
Category = Annotated[TrimmedStr, Field(min_length=1, max_length=50)]
Description = Annotated[TrimmedStr, Field(max_length=1000)]
# BR-03: unit price must be greater than zero, with at most two decimal places.
UnitPrice = Annotated[Decimal, Field(gt=0, max_digits=12, decimal_places=2)]


class ProductCreate(ApiModel):
    name: ProductName
    description: Description | None = None
    category: Category
    unit_price: UnitPrice
    # BR-04: opening stock can be zero, never negative.
    quantity: Annotated[int, Field(strict=True, ge=0)] = 0


class ProductUpdate(ApiModel):
    """Partial update.

    Stock quantity is deliberately absent: it only changes through movements (BR-09). Unknown
    fields are rejected, so a client trying to set `quantity` gets a clear error.
    """

    model_config = ConfigDict(from_attributes=True, extra="forbid")

    name: ProductName | None = None
    description: Description | None = None
    category: Category | None = None
    unit_price: UnitPrice | None = None


class ProductRead(ApiModel):
    id: int
    name: str
    description: str | None
    category: str
    unit_price: Money
    quantity: int
    stock_value: Money
    created_at: datetime
    updated_at: datetime
