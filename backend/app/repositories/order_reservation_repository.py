from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OrderReservation


class OrderReservationRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_for_update(self, order_id: str) -> OrderReservation | None:
        """Locks the reservation, so two deliveries of one message are handled one at a time."""
        stmt = (
            select(OrderReservation).where(OrderReservation.order_id == order_id).with_for_update()
        )
        return self.session.scalars(stmt).one_or_none()
