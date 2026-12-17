from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_session

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


class Pagination(BaseModel):
    limit: int
    offset: int


def pagination(
    settings: SettingsDep,
    limit: Annotated[int, Query(ge=1, description="Page size")] = 20,
    offset: Annotated[int, Query(ge=0, description="Items to skip")] = 0,
) -> Pagination:
    return Pagination(limit=min(limit, settings.max_page_size), offset=offset)


PaginationDep = Annotated[Pagination, Depends(pagination)]
