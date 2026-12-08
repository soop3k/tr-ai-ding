from __future__ import annotations

from collections.abc import Callable
from typing import Any

from django.db import connections
from django.db.backends.base.base import BaseDatabaseWrapper
from django.db.backends.signals import connection_created
from opentelemetry import trace


def _trace_query(
    execute: Callable[..., Any],
    sql: str,
    params: Any,
    many: bool,
    context: dict[str, Any],
) -> Any:
    if not trace.get_current_span().is_recording():
        return execute(sql, params, many, context)

    tracer = trace.get_tracer("traiding.db")
    with tracer.start_as_current_span(
        "db.query",
        kind=trace.SpanKind.CLIENT,
        attributes={"db.system.name": context["connection"].vendor},
        record_exception=False,
        set_status_on_exception=False,
    ) as span:
        try:
            return execute(sql, params, many, context)
        except Exception:
            # SQL, parameters and driver exception text can carry sensitive data.
            span.set_status(trace.StatusCode.ERROR)
            raise


def _instrument_connection(
    sender: object, connection: BaseDatabaseWrapper, **kwargs: object
) -> None:
    if _trace_query not in connection.execute_wrappers:
        connection.execute_wrappers.append(_trace_query)


def instrument_database() -> None:
    connection_created.connect(_instrument_connection)
    for connection in connections.all(initialized_only=True):
        _instrument_connection(type(connection), connection)
