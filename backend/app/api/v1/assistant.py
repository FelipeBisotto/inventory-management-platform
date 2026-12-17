from fastapi import APIRouter

from app.api.deps import SessionDep, SettingsDep
from app.schemas.assistant import AssistantRequest, AssistantResponse
from app.schemas.common import ErrorResponse
from app.services.agent.service import AssistantService

router = APIRouter(prefix="/assistant", tags=["Assistant"])


@router.post(
    "/commands",
    response_model=AssistantResponse,
    response_model_exclude_none=True,
    responses={
        404: {"model": ErrorResponse, "description": "Product in the command does not exist"},
        422: {"model": ErrorResponse, "description": "Command not understood or rule violated"},
    },
)
def run_command(
    request: AssistantRequest, session: SessionDep, settings: SettingsDep
) -> AssistantResponse:
    """Runs a natural language command, e.g. `sell 3 Notebook` or `sales last month`."""
    return AssistantService(session, settings).handle(request.command)
