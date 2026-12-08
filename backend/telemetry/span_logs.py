from __future__ import annotations

import json
import logging
from datetime import UTC, datetime

from opentelemetry.sdk.trace import ReadableSpan, SpanProcessor


_EVENTS = {
    ("traiding.http", "POST /api/v1/system/jobs/diagnostic"): "diagnostic.accept",
    ("traiding.outbox", "outbox.publish"): "outbox.publish",
    ("traiding.kafka", "kafka.consume"): "kafka.consume",
    ("traiding.worker", "worker.process"): "worker.process",
    ("traiding.flow", "diagnostic.flow"): "diagnostic.flow",
}


class DiagnosticSpanLogs(SpanProcessor):
    """Write bounded, correlated events for the Docker log collector."""

    def __init__(self) -> None:
        self.logger = logging.getLogger(__name__)
        self.logger.setLevel(logging.INFO)
        self.logger.propagate = False
        self.logger.addHandler(logging.StreamHandler())

    def on_end(self, span: ReadableSpan) -> None:
        if span.instrumentation_scope is None or span.context is None:
            return
        event = _EVENTS.get((span.instrumentation_scope.name, span.name))
        if event is None:
            return
        level = logging.ERROR if span.status.status_code.name == "ERROR" else logging.INFO
        self.logger.log(
            level,
            json.dumps(
                {
                    "timestamp": datetime.now(UTC).isoformat(),
                    "level": logging.getLevelName(level),
                    "service": span.resource.attributes["service.name"],
                    "environment": span.resource.attributes["deployment.environment"],
                    "event": event,
                    "message": event,
                    "trace_id": f"{span.context.trace_id:032x}",
                    "span_id": f"{span.context.span_id:016x}",
                }
            ),
        )
