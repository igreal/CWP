"""CWP10 G5 · observabilidad OpenTelemetry opt-in.

Con ``OTEL_ENABLED=true`` instrumenta FastAPI, SQLAlchemy y requests, y exporta
trazas OTLP HTTP al collector del stack (Tempo local; el collector hace fanout
al OTLP del cliente si está configurado en deploy/otel-collector.yaml).

Sin OTEL_ENABLED: no-op — cero dependencias activas, cero coste.
"""
from __future__ import annotations

from app.core.config import settings
from app.core.logger import get_logger

logger = get_logger("cwp.otel")
_initialized = False


def init_otel(app=None) -> bool:
    """Activa la instrumentación si OTEL_ENABLED. Devuelve True si quedó activa."""
    global _initialized
    if _initialized:
        return True
    if not settings.OTEL_ENABLED:
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor

        provider = TracerProvider(resource=Resource.create({
            "service.name": settings.OTEL_SERVICE_NAME,
            "service.version": "10.0.0-dev",
        }))
        provider.add_span_processor(BatchSpanProcessor(
            OTLPSpanExporter(endpoint=f"{settings.OTEL_EXPORTER_OTLP_ENDPOINT.rstrip('/')}/v1/traces")))
        trace.set_tracer_provider(provider)

        if app is not None:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
            FastAPIInstrumentor.instrument_app(app)
        try:
            from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
            from app.core.database import engine
            SQLAlchemyInstrumentor().instrument(engine=engine)
        except Exception as exc:  # noqa: BLE001 — parcialmente instrumentado es mejor que nada
            logger.warning("OTel: SQLAlchemy no instrumentado", extra_data={"error": str(exc)})
        try:
            from opentelemetry.instrumentation.requests import RequestsInstrumentor
            RequestsInstrumentor().instrument()
        except Exception:  # noqa: BLE001
            pass

        _initialized = True
        logger.info("OTel activo", extra_data={
            "endpoint": settings.OTEL_EXPORTER_OTLP_ENDPOINT,
            "service": settings.OTEL_SERVICE_NAME,
        })
        return True
    except ImportError as exc:
        logger.warning("OTel pedido pero paquetes no instalados", extra_data={"error": str(exc)})
        return False


def current_trace_id() -> str | None:
    """trace_id activo para vincular runs/releases/firmas con la traza OTel."""
    if not _initialized:
        return None
    try:
        from opentelemetry import trace
        ctx = trace.get_current_span().get_span_context()
        return format(ctx.trace_id, "032x") if ctx and ctx.is_valid else None
    except Exception:  # noqa: BLE001
        return None
