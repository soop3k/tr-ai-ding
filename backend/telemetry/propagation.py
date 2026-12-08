"""Reusable W3C propagation and diagnostic-sanitization helpers."""

from __future__ import annotations

import json
import re
import secrets
from collections.abc import Mapping, MutableMapping
from typing import Any

from opentelemetry.propagate import extract
from opentelemetry.trace import (
    NonRecordingSpan,
    SpanContext,
    TraceFlags,
    TraceState,
    get_current_span,
    set_span_in_context,
)
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator

TRACEPARENT_HEADER = "traceparent"
CORRELATION_HEADER = "x-correlation-id"
_CORRELATION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")


def _valid_traceparent(value: str) -> bool:
    context = TraceContextTextMapPropagator().extract(carrier={TRACEPARENT_HEADER: value})
    return get_current_span(context).get_span_context().is_valid


def inject_context(
    headers: MutableMapping[str, str], *, traceparent: str, correlation_id: str
) -> None:
    if not _valid_traceparent(traceparent):
        raise ValueError("traceparent must be a valid W3C context")
    if not _CORRELATION.fullmatch(correlation_id):
        raise ValueError("correlation_id contains unsupported characters")
    headers.clear()
    headers.update({TRACEPARENT_HEADER: traceparent, CORRELATION_HEADER: correlation_id})


def extract_context(headers: Mapping[str, str]) -> tuple[str | None, str | None]:
    traceparent = headers.get(TRACEPARENT_HEADER)
    correlation_id = headers.get(CORRELATION_HEADER)
    if traceparent is None or not _valid_traceparent(traceparent):
        traceparent = None
    if correlation_id is None or not _CORRELATION.fullmatch(correlation_id):
        correlation_id = None
    return traceparent, correlation_id


def context_from_headers(headers: Mapping[str, str]) -> Any:
    traceparent, _ = extract_context(headers)
    return extract({TRACEPARENT_HEADER: traceparent} if traceparent else {})


def traceparent_from_current_context() -> str:
    """Return a valid W3C traceparent, even for non-HTTP callers."""
    span = get_current_span()
    if not span.get_span_context().is_valid:
        context = set_span_in_context(
            NonRecordingSpan(
                SpanContext(
                    trace_id=secrets.randbits(128),
                    span_id=secrets.randbits(64),
                    is_remote=False,
                    trace_flags=TraceFlags(TraceFlags.SAMPLED),
                    trace_state=TraceState(),
                )
            )
        )
    else:
        context = None
    carrier: dict[str, str] = {}
    from opentelemetry.propagate import inject

    inject(carrier, context=context)
    value = carrier.get(TRACEPARENT_HEADER)
    if value is None or not _valid_traceparent(value):
        raise RuntimeError("could not create a valid W3C traceparent")
    return value


def trace_id_from_headers(headers: Mapping[str, str]) -> str:
    traceparent, _ = extract_context(headers)
    if traceparent is None:
        return "invalid"
    context = context_from_headers({TRACEPARENT_HEADER: traceparent})
    trace_id = get_current_span(context).get_span_context().trace_id
    return f"{trace_id:032x}"


def outbox_headers(correlation_id: str) -> dict[str, str]:
    headers = {CORRELATION_HEADER: correlation_id}
    inject_context(
        headers, traceparent=traceparent_from_current_context(), correlation_id=correlation_id
    )
    return headers


def diagnostics(*, trace_id: str, correlation_id: str, payload: Mapping[str, Any]) -> str:
    safe_trace_id = trace_id if re.fullmatch(r"[0-9a-f]{32}", trace_id) else "invalid"
    safe_correlation_id = correlation_id if _CORRELATION.fullmatch(correlation_id) else "invalid"
    return json.dumps(
        {
            "trace_id": safe_trace_id,
            "correlation_id": safe_correlation_id,
            "payload": {"present": bool(payload)},
        },
        sort_keys=True,
    )
