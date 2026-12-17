from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models import MovementType, StockMovement


class StockMovementRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def add(self, movement: StockMovement) -> StockMovement:
        self.session.add(movement)
        self.session.flush()
        return movement

    def list(
        self,
        *,
        limit: int,
        offset: int,
        product_id: int | None = None,
        movement_type: MovementType | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> tuple[Sequence[StockMovement], int]:
        stmt = select(StockMovement)
        if product_id is not None:
            stmt = stmt.where(StockMovement.product_id == product_id)
        if movement_type is not None:
            stmt = stmt.where(StockMovement.type == movement_type)
        if start is not None:
            stmt = stmt.where(StockMovement.occurred_at >= start)
        if end is not None:
            stmt = stmt.where(StockMovement.occurred_at < end)

        total = self.session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        items = self.session.scalars(
            stmt.options(joinedload(StockMovement.product))
            .order_by(StockMovement.occurred_at.desc(), StockMovement.id.desc())
            .limit(limit)
            .offset(offset)
        ).all()
        return items, total

    def list_in_period(self, start: datetime, end: datetime) -> Sequence[StockMovement]:
        """Every movement in [start, end), oldest first. Used by (unpaginated) exports."""
        stmt = (
            select(StockMovement)
            .options(joinedload(StockMovement.product))
            .where(StockMovement.occurred_at >= start, StockMovement.occurred_at < end)
            .order_by(StockMovement.occurred_at, StockMovement.id)
        )
        return self.session.scalars(stmt).all()
