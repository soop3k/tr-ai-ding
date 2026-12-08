from __future__ import annotations

import re
from types import SimpleNamespace

import pytest
from django.db import DatabaseError
from opentelemetry.trace import StatusCode
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from telemetry import database
from telemetry.propagation import outbox_headers


pytestmark = pytest.mark.unit


def test_outbox_headers_always_contain_valid_w3c_traceparent() -> None:
    headers = outbox_headers("corr-123")

    assert re.fullmatch(r"00-[0-9a-f]{32}-[0-9a-f]{16}-0[1-9a-f]", headers["traceparent"])
    assert headers["x-correlation-id"] == "corr-123"


@pytest.mark.parametrize("error_type", [DatabaseError, RuntimeError])
def test_database_query_exports_only_safe_error_details(monkeypatch, error_type) -> None:
    marker = "poc03-private-query-marker"
    failure = error_type(marker)
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("test")
    monkeypatch.setattr(database.trace, "get_tracer", provider.get_tracer)

    def fail_query(*args: object) -> None:
        raise failure

    try:
        with tracer.start_as_current_span("parent"):
            with pytest.raises(error_type) as raised:
                database._trace_query(
                    fail_query,
                    "SELECT %s /* private-sql */",
                    ["private-parameter"],
                    False,
                    {"connection": SimpleNamespace(vendor="postgresql")},
                )
        assert raised.value is failure
        (span,) = (span for span in exporter.get_finished_spans() if span.name == "db.query")
        data = span.to_json()
        assert marker not in data
        assert "private-sql" not in data
        assert "private-parameter" not in data
        assert span.status.status_code is StatusCode.ERROR
        assert span.status.description is None
        assert not span.events
    finally:
        provider.shutdown()
