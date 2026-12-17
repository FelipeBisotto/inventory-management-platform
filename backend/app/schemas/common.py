from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
    model_validator,
)

# Money is handled as Decimal internally (no float rounding errors) and serialized as a JSON
# number, which is what API clients expect.
Money = Annotated[Decimal, PlainSerializer(float, return_type=float, when_used="json")]

TrimmedStr = Annotated[str, StringConstraints(strip_whitespace=True)]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page[T](BaseModel):
    items: list[T]
    total: int
    limit: int
    offset: int


class Period(BaseModel):
    """Closed date interval. Both ends are inclusive (BR-19)."""

    start: date
    end: date

    @model_validator(mode="after")
    def check_order(self) -> "Period":
        if self.start > self.end:
            raise ValueError("start date must be on or before end date")
        return self


class ErrorBody(BaseModel):
    code: str
    message: str
    details: list[dict[str, object]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


PositiveInt = Annotated[int, Field(strict=True, gt=0)]
