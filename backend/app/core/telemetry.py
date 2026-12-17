"""OpenTelemetry setup.

Tracing is opt-in (`OTEL_ENABLED=true`) so local development and tests do not need a collector.
When enabled, every HTTP request and SQL query becomes a span exported over OTLP/HTTP.
"""

import logging

from fastapi import FastAPI
from sqlalchemy.engine import Engine

from app.core.config import Settings

logger = logging.getLogger(__name__)


def setup_telemetry(app: FastAPI, engine: Engine, settings: Settings) -> None:
    if not settings.otel_enabled:
        return

    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    resource = Resource.create(
        {"service.name": settings.otel_service_name, "deployment.environment": settings.environment}
    )
    provider = TracerProvider(resource=resource)
    exporter = OTLPSpanExporter(endpoint=f"{settings.otel_exporter_otlp_endpoint}/v1/traces")
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)

    FastAPIInstrumentor.instrument_app(app, excluded_urls="health/.*")
    SQLAlchemyInstrumentor().instrument(engine=engine)  # type: ignore[no-untyped-call]
    logger.info(
        "OpenTelemetry tracing enabled",
        extra={"otlp_endpoint": settings.otel_exporter_otlp_endpoint},
    )
