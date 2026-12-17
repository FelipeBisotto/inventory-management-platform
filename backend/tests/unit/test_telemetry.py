import json
import logging

from fastapi import FastAPI
from opentelemetry.sdk.trace import TracerProvider
from sqlalchemy import create_engine

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.core.telemetry import setup_telemetry


def _format(message: str) -> dict[str, object]:
    record = logging.LogRecord("test", logging.INFO, __file__, 1, message, (), None)
    return json.loads(JsonFormatter().format(record))  # type: ignore[no-any-return]


def test_json_log_carries_the_active_trace_and_span() -> None:
    tracer = TracerProvider().get_tracer(__name__)

    with tracer.start_as_current_span("request") as span:
        payload = _format("inside a span")

    context = span.get_span_context()
    assert payload["trace_id"] == format(context.trace_id, "032x")
    assert payload["span_id"] == format(context.span_id, "016x")


def test_json_log_has_no_trace_fields_outside_a_span() -> None:
    payload = _format("no span")

    assert "trace_id" not in payload
    assert "span_id" not in payload


def test_telemetry_is_a_no_op_when_disabled() -> None:
    app = FastAPI()
    handlers_before = list(logging.getLogger().handlers)

    setup_telemetry(app, create_engine("sqlite://"), Settings(otel_enabled=False))

    assert logging.getLogger().handlers == handlers_before
    assert not getattr(app, "_is_instrumented_by_opentelemetry", False)


def test_telemetry_sets_up_traces_metrics_and_logs_when_enabled() -> None:
    from opentelemetry import metrics, trace
    from opentelemetry.instrumentation.logging.handler import LoggingHandler
    from opentelemetry.instrumentation.pika import PikaInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.logs import get_logger_provider

    app = FastAPI()
    root = logging.getLogger()
    handlers_before = list(root.handlers)
    settings = Settings(otel_enabled=True, otel_exporter_otlp_endpoint="http://127.0.0.1:9")

    try:
        setup_telemetry(app, create_engine("sqlite://"), settings)

        assert getattr(app, "_is_instrumented_by_opentelemetry", False)
        assert any(isinstance(h, LoggingHandler) for h in root.handlers)
        assert type(trace.get_tracer_provider()).__name__ == "TracerProvider"
        assert type(metrics.get_meter_provider()).__name__ == "MeterProvider"
        assert type(get_logger_provider()).__name__ == "LoggerProvider"
    finally:
        root.handlers = handlers_before
        SQLAlchemyInstrumentor().uninstrument()  # type: ignore[no-untyped-call]
        PikaInstrumentor().uninstrument()  # type: ignore[no-untyped-call]
        for provider in (trace.get_tracer_provider(), metrics.get_meter_provider()):
            getattr(provider, "shutdown", lambda: None)()
