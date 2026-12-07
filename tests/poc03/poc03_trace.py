"""Small, test-owned W3C propagation and diagnostic-sanitization seam."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, MutableMapping
from typing import Any

from opentelemetry.propagate import extract
from opentelemetry.trace import get_current_span
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

TRACEPARENT_HEADER = "traceparent"
CORRELATION_HEADER = "x-correlation-id"
_CORRELATION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def _valid_traceparent(value: str) -> bool:
    """Return whether *value* is a valid W3C trace-parent header."""
    carrier = {TRACEPARENT_HEADER: value}
    context = TraceContextTextMapPropagator().extract(carrier=carrier)
    span_context = get_current_span(context).get_span_context()
    return span_context.is_valid


def inject_context(
    headers: MutableMapping[str, str], *, traceparent: str, correlation_id: str
) -> None:
    """Write only validated tracing fields into durable message headers."""
    if not _valid_traceparent(traceparent):
        raise ValueError("traceparent must be a valid W3C context")
    if not _CORRELATION.fullmatch(correlation_id):
        raise ValueError("correlation_id contains unsupported characters")
    headers.clear()
    headers.update({TRACEPARENT_HEADER: traceparent, CORRELATION_HEADER: correlation_id})


def extract_context(headers: Mapping[str, str]) -> tuple[str | None, str | None]:
    """Extract safe trace and correlation values; reject malformed input."""
    traceparent = headers.get(TRACEPARENT_HEADER)
    correlation_id = headers.get(CORRELATION_HEADER)
    if traceparent is None or not _valid_traceparent(traceparent):
        traceparent = None
    if correlation_id is None or not _CORRELATION.fullmatch(correlation_id):
        correlation_id = None
    return traceparent, correlation_id


def context_from_headers(headers: Mapping[str, str]) -> Any:
    """Return an OpenTelemetry context, ignoring malformed durable headers."""
    traceparent, _ = extract_context(headers)
    return extract({TRACEPARENT_HEADER: traceparent} if traceparent else {})


def diagnostics(*, trace_id: str, correlation_id: str, payload: Mapping[str, Any]) -> str:
    """Render fixed-shape diagnostics without attacker-controlled payload data."""
    safe_trace_id = trace_id if re.fullmatch(r"[0-9a-f]{32}", trace_id) else "invalid"
    safe_correlation_id = (
        correlation_id if _CORRELATION.fullmatch(correlation_id) else "invalid"
    )
    return json.dumps(
        {
            "trace_id": safe_trace_id,
            "correlation_id": safe_correlation_id,
            "payload": {"present": bool(payload)},
        },
        sort_keys=True,
    )
