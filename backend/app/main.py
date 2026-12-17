import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health
from app.api.errors import register_error_handlers
from app.api.middleware import REQUEST_ID_HEADER, RequestContextMiddleware
from app.api.v1 import assistant, dashboard, products, reports, stock_movements
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.telemetry import setup_telemetry
from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("application started")
    yield
    # Graceful shutdown: return pooled connections before the process exits.
    engine.dispose()
    logger.info("application stopped")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Inventory management API: products, stock movements, dashboard KPIs, "
            "reports and a natural language assistant."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER, "Content-Disposition"],
    )
    register_error_handlers(app)

    api_v1 = APIRouter(prefix="/api/v1")
    for module in (products, stock_movements, dashboard, reports, assistant):
        api_v1.include_router(module.router)
    app.include_router(api_v1)
    app.include_router(health.router)

    setup_telemetry(app, engine, settings)
    return app


app = create_app()
