from __future__ import annotations

from typing import Any, Callable

from opentelemetry import trace

from .propagation import context_from_headers
from .runtime import configure_telemetry


class OpenTelemetryMiddleware:
    def __init__(self, get_response: Callable[[Any], Any]) -> None:
        configure_telemetry()
        self.get_response = get_response
        self.tracer = trace.get_tracer("traiding.http")

    def __call__(self, request: Any) -> Any:
        headers = {
            "traceparent": request.META.get("HTTP_TRACEPARENT", ""),
            "x-correlation-id": request.META.get("HTTP_X_CORRELATION_ID", ""),
        }
        with self.tracer.start_as_current_span(
            f"{request.method} {request.path}", context=context_from_headers(headers)
        ) as span:
            span.set_attribute("http.request.method", request.method)
            span.set_attribute("url.path", request.path)
            response = self.get_response(request)
            span.set_attribute("http.response.status_code", response.status_code)
            return response
