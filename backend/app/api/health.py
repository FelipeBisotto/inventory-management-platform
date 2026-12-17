from fastapi import APIRouter, status
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.deps import SessionDep

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/live")
def liveness() -> dict[str, str]:
    """The process is up. Used by the container orchestrator to restart a stuck process."""
    return {"status": "ok"}


@router.get("/ready")
def readiness(session: SessionDep) -> JSONResponse:
    """The API can serve traffic: the database answers."""
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "unavailable", "database": "down"},
        )
    return JSONResponse(content={"status": "ok", "database": "up"})
