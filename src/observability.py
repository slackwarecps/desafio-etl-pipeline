from __future__ import annotations

import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Callable

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter


SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", "etl-pdf-csv")
OTLP_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
_configured = False
_tracer = None
_otel_logger = None
_console_logger = logging.getLogger("pipeline")


def configure_observability() -> None:
    global _configured, _tracer, _otel_logger
    if _configured:
        return
    _configured = True
    resource = Resource.create({"service.name": SERVICE_NAME})

    tracer_provider = TracerProvider(resource=resource)
    if os.getenv("OTEL_ENABLED", "false").lower() == "true":
        tracer_provider.add_span_processor(
            BatchSpanProcessor(OTLPSpanExporter(endpoint=OTLP_ENDPOINT, insecure=True))
        )
    trace.set_tracer_provider(tracer_provider)
    _tracer = trace.get_tracer(SERVICE_NAME)

    logger_provider = LoggerProvider(resource=resource)
    if os.getenv("OTEL_ENABLED", "false").lower() == "true":
        logger_provider.add_log_record_processor(
            BatchLogRecordProcessor(OTLPLogExporter(endpoint=OTLP_ENDPOINT, insecure=True))
        )
        logging.getLogger().addHandler(LoggingHandler(level=logging.INFO, logger_provider=logger_provider))
    _otel_logger = logger_provider.get_logger(SERVICE_NAME)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _trace_id(span: Any) -> str:
    return format(span.get_span_context().trace_id, "032x")


def emit_log(message: str, *, trace_id: str = "", **attributes: Any) -> None:
    configure_observability()
    event = {"message": message, "trace_id": trace_id, **attributes}
    _console_logger.info(json.dumps(event, ensure_ascii=False, default=str))
    if _otel_logger is not None:
        _otel_logger.emit(body=message, attributes={"trace_id": trace_id, **attributes})


def observed_node(name: str, function: Callable[[dict], dict]) -> Callable[[dict], dict]:
    def run(state: dict) -> dict:
        configure_observability()
        started = _now()
        trace_id = state.get("trace_id", "")
        correlation_id = state.get("correlation_id", "")
        with _tracer.start_as_current_span(f"pipeline.{name}") as span:
            emit_log(f"Agente {name} iniciado", trace_id=trace_id, correlation_id=correlation_id, agente=name, inicio=started.isoformat())
            try:
                result = function(state)
                finished = _now()
                duration_ms = round((finished - started).total_seconds() * 1000, 2)
                span.set_attributes({
                    "trace_id": trace_id,
                    "correlation_id": correlation_id,
                    "inicio": started.isoformat(),
                    "fim": finished.isoformat(),
                    "duracao_ms": duration_ms,
                    "agente": name,
                })
                emit_log(f"Agente {name} concluído", trace_id=trace_id, correlation_id=correlation_id, agente=name, inicio=started.isoformat(), fim=finished.isoformat(), duracao_ms=duration_ms)
                return result
            except Exception as error:
                finished = _now()
                duration_ms = round((finished - started).total_seconds() * 1000, 2)
                span.record_exception(error)
                span.set_status(Status(StatusCode.ERROR, str(error)))
                span.set_attributes({"trace_id": trace_id, "correlation_id": correlation_id, "inicio": started.isoformat(), "fim": finished.isoformat(), "duracao_ms": duration_ms, "agente": name})
                emit_log(f"Agente {name} falhou", trace_id=trace_id, correlation_id=correlation_id, agente=name, inicio=started.isoformat(), fim=finished.isoformat(), duracao_ms=duration_ms, erro=str(error))
                raise
    return run


def invoke_observed(compiled_graph: Any, state: dict) -> dict:
    configure_observability()
    started = _now()
    correlation_id = state.get("correlation_id", "")
    with _tracer.start_as_current_span("pipeline.orquestracao") as span:
        trace_id = _trace_id(span)
        emit_log("Orquestração iniciada", trace_id=trace_id, correlation_id=correlation_id, inicio=started.isoformat())
        try:
            result = compiled_graph.invoke({**state, "trace_id": trace_id, "started_at": started.isoformat(), "correlation_id": correlation_id})
            finished = _now()
            duration_ms = round((finished - started).total_seconds() * 1000, 2)
            span.set_attributes({"trace_id": trace_id, "correlation_id": correlation_id, "inicio": started.isoformat(), "fim": finished.isoformat(), "duracao_ms": duration_ms})
            emit_log("Orquestração concluída", trace_id=trace_id, correlation_id=correlation_id, inicio=started.isoformat(), fim=finished.isoformat(), duracao_ms=duration_ms)
            return {**result, "trace_id": trace_id, "correlation_id": correlation_id, "started_at": started.isoformat(), "finished_at": finished.isoformat(), "duration_ms": duration_ms}
        except Exception as error:
            finished = _now()
            duration_ms = round((finished - started).total_seconds() * 1000, 2)
            span.record_exception(error)
            span.set_status(Status(StatusCode.ERROR, str(error)))
            span.set_attributes({"trace_id": trace_id, "correlation_id": correlation_id, "inicio": started.isoformat(), "fim": finished.isoformat(), "duracao_ms": duration_ms})
            emit_log("Orquestração falhou", trace_id=trace_id, correlation_id=correlation_id, inicio=started.isoformat(), fim=finished.isoformat(), duracao_ms=duration_ms, erro=str(error))
            raise
