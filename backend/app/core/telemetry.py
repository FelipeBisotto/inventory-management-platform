"""OpenTelemetry setup.

Telemetry is opt-in (`OTEL_ENABLED=true`) so local development and tests do not need a collector.
When enabled, the API exports the three signals over OTLP/HTTP to one endpoint, usually the
OpenTelemetry Collector of the shared observability stack (fbbstock-platform):

- traces: every HTTP request, SQL query and RabbitMQ message becomes a span;
- metrics: HTTP server metrics plus the business metrics in `app.core.metrics`;
- logs: every log record, linked to the trace and span that were active when it was written.
"""

import logging

from fastapi import FastAPI
from sqlalchemy.engine import Engine

from app.core.config import Settings

logger = logging.getLogger(__name__)


def setup_telemetry(app: FastAPI | None, engine: Engine, settings: Settings) -> None:
    """Installs the providers and instruments the app (if any), the database and RabbitMQ."""
    if not settings.otel_enabled:
        return

    from opentelemetry import metrics, trace
    from opentelemetry.exporter.otlp.proto.http.log_exporter import OTLPLogExporter
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.logging.handler import LoggingHandler
    from opentelemetry.instrumentation.pika import PikaInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.logs import set_logger_provider
    from opentelemetry.sdk.logs import LoggerProvider
    from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    endpoint = settings.otel_exporter_otlp_endpoint.rstrip("/")
    resource = Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": app.version if app else settings.app_version,
            "deployment.environment": settings.environment,
        }
    )

    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(
        BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{endpoint}/v1/traces"))
    )
    trace.set_tracer_provider(tracer_provider)

    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=f"{endpoint}/v1/metrics"),
        export_interval_millis=settings.otel_metric_export_interval_ms,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)

    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=f"{endpoint}/v1/logs"))
    )
    set_logger_provider(logger_provider)
    # Stdout logs stay as they are; this handler sends a copy of each record over OTLP.
    logging.getLogger().addHandler(LoggingHandler(logger_provider=logger_provider))

    if app is not None:
        FastAPIInstrumentor.instrument_app(
            app,
            excluded_urls="health/.*",
            tracer_provider=tracer_provider,
            meter_provider=meter_provider,
        )
    SQLAlchemyInstrumentor().instrument(  # type: ignore[no-untyped-call]
        engine=engine, tracer_provider=tracer_provider, meter_provider=meter_provider
    )
    # Trace context travels in message headers, so a trace continues across the broker.
    PikaInstrumentor().instrument(tracer_provider=tracer_provider)  # type: ignore[no-untyped-call]
    logger.info(
        "OpenTelemetry enabled: traces, metrics and logs",
        extra={"otlp_endpoint": endpoint},
    )
