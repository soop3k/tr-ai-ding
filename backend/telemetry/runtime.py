from __future__ import annotations

import os
from functools import lru_cache

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from .database import instrument_database
from .span_logs import DiagnosticSpanLogs


@lru_cache(maxsize=1)
def configure_telemetry() -> None:
    if os.getenv("OTEL_SDK_DISABLED", "false").lower() == "true":
        return
    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": os.getenv("OTEL_SERVICE_NAME", "traiding-backend"),
                "deployment.environment": os.getenv("OTEL_ENVIRONMENT", "development"),
            }
        )
    )
    provider.add_span_processor(DiagnosticSpanLogs())
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if endpoint:
        provider.add_span_processor(
            BatchSpanProcessor(
                OTLPSpanExporter(
                    endpoint=f"{endpoint.rstrip('/')}/v1/traces",
                    timeout=float(os.getenv("OTEL_EXPORTER_OTLP_TIMEOUT", "5")),
                )
            )
        )
    trace.set_tracer_provider(provider)
    instrument_database()
