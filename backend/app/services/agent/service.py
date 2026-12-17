from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.models import MovementType
from app.repositories.analytics_repository import AnalyticsRepository
from app.repositories.product_repository import ProductRepository
from app.schemas.assistant import (
    AssistantResponse,
    RegisterMovementIntent,
    SalesQueryIntent,
)
from app.schemas.common import Period
from app.schemas.stock_movement import StockMovementCreate
from app.services.agent.parser import CommandInterpreter, RuleBasedInterpreter
from app.services.inventory_service import InventoryService
from app.services.period import to_datetime_range, today


class AssistantService:
    """Executes intents through the same services used by the REST API.

    The assistant never touches the database directly, so it is bound by exactly the same
    business rules (stock checks, price snapshots, locking) as the regular endpoints.
    """

    def __init__(
        self,
        session: Session,
        settings: Settings,
        interpreter: CommandInterpreter | None = None,
    ) -> None:
        self.settings = settings
        self.interpreter = interpreter or RuleBasedInterpreter()
        self.products = ProductRepository(session)
        self.inventory = InventoryService(session)
        self.analytics = AnalyticsRepository(session)

    def handle(self, command: str) -> AssistantResponse:
        intent = self.interpreter.interpret(command, today=today(self.settings.business_timezone))
        if isinstance(intent, RegisterMovementIntent):
            return self._register_movement(intent)
        return self._sales_query(intent)

    def _register_movement(self, intent: RegisterMovementIntent) -> AssistantResponse:
        product = self.products.find_by_name(intent.product_name, accent_insensitive=True)
        if product is None:
            raise NotFoundError(f"I could not find a product named '{intent.product_name}'.")

        movement = self.inventory.register_movement(
            StockMovementCreate(product_id=product.id, type=intent.type, quantity=intent.quantity)
        )
        verb = "Added" if intent.type is MovementType.INBOUND else "Removed"
        preposition = "to" if intent.type is MovementType.INBOUND else "from"
        return AssistantResponse(
            action="register_movement",
            message=(
                f"{verb} {intent.quantity} unit(s) {preposition} '{product.name}'. "
                f"Stock is now {product.quantity}."
            ),
            movement_id=movement.id,
            product_name=product.name,
            movement_type=intent.type,
            quantity=intent.quantity,
            stock_after=product.quantity,
        )

    def _sales_query(self, intent: SalesQueryIntent) -> AssistantResponse:
        period = Period(start=intent.start, end=intent.end)
        start, end = to_datetime_range(period, self.settings.business_timezone)
        totals = self.analytics.sales_totals(start, end)
        return AssistantResponse(
            action="sales_query",
            message=(
                f"{totals.items_sold} item(s) sold {intent.label}, "
                f"totaling {self.settings.currency} {totals.revenue:,.2f}."
            ),
            start=intent.start,
            end=intent.end,
            revenue=totals.revenue,
            items_sold=totals.items_sold,
        )
