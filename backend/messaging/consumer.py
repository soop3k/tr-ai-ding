from __future__ import annotations

import asyncio
import logging
import threading
from datetime import datetime
from typing import Literal
from typing import Any
from uuid import UUID

from aiokafka.errors import IllegalStateError  # type: ignore[import-untyped]
from faststream import AckPolicy
from faststream.kafka import KafkaMessage
from faststream.kafka.message import KafkaAckableMessage
from opentelemetry import trace
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from jobs.command_routing import COMMAND_GROUPS, LEGACY_COMMANDS
from telemetry.propagation import context_from_headers, trace_id_from_headers


logger = logging.getLogger(__name__)

_invalid_command_count = 0
_invalid_command_count_lock = threading.Lock()
INVALID_COMMAND_METRIC = "traiding_consumer_invalid_commands_total"


def invalid_command_count() -> int:
    """Return the process-local invalid-command counter.

    The counter has no record-derived labels, so malformed input cannot create
    unbounded metric cardinality. A process-local counter is sufficient until
    the runtime metrics exporter is enabled.
    """
    with _invalid_command_count_lock:
        return _invalid_command_count


def _record_invalid_command() -> int:
    global _invalid_command_count
    with _invalid_command_count_lock:
        _invalid_command_count += 1
        return _invalid_command_count


def _delivery_position(message: Any) -> dict[str, Any]:
    topic = getattr(message, "topic", None)
    if topic is not None:
        topic = "".join(char for char in str(topic) if char.isprintable())[:255] or None
    position: dict[str, Any] = {"topic": topic}
    for field in ("partition", "offset"):
        value = getattr(message, field, None)
        position[field] = value if isinstance(value, int) and not isinstance(value, bool) else None
    return position


class DiagnosticPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    generation: int
    attempt_in_generation: int
    mode: Literal["SUCCESS", "FAILURE_ONCE", "FAILURE_ALWAYS"]


class DiagnosticCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID
    message_type: Literal["RunSystemDiagnostic"]
    message_kind: Literal["COMMAND"]
    schema_version: Literal[1]
    correlation_id: UUID
    causation_id: UUID | None
    timestamp: datetime
    source: Literal["system"]
    payload: DiagnosticPayload


class MarketImportPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    generation: int = Field(strict=True, ge=1)
    attempt_in_generation: int = Field(strict=True, ge=1)
    # Optional legacy input fields keep already-published v1 commands
    # consumable. Job Registry, not the broker body, owns business inputs.
    instrument_id: UUID | None = None
    interval: Literal["5m", "15m", "1h", "1D"] | None = None
    feed: Literal["iex", "sip"] | None = None
    adjustment: Literal["raw", "split", "dividend", "all"] | None = None
    from_: datetime | None = Field(default=None, alias="from")
    to: datetime | None = None


class MarketImportCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID
    message_type: Literal["ImportMarketData"]
    message_kind: Literal["COMMAND"]
    schema_version: Literal[1]
    correlation_id: UUID
    causation_id: UUID | None
    timestamp: datetime
    source: Literal["market-data"]
    payload: MarketImportPayload


class SourceTestPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    generation: int = Field(strict=True, ge=1)
    attempt_in_generation: int = Field(strict=True, ge=1)


class SourceTestCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID
    message_type: Literal["TestMarketDataSource"]
    message_kind: Literal["COMMAND"]
    schema_version: Literal[1]
    correlation_id: UUID
    causation_id: UUID | None
    timestamp: datetime
    source: Literal["market-data"]
    payload: SourceTestPayload


class TechnicalAnalysisPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_id: UUID
    generation: int = Field(strict=True, ge=1)
    attempt_in_generation: int = Field(strict=True, ge=1)


class TechnicalAnalysisCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID
    message_type: Literal["RunTechnicalAnalysis", "RunAIAnalysis", "RunFullAnalysis"]
    message_kind: Literal["COMMAND"]
    schema_version: Literal[1]
    correlation_id: UUID
    causation_id: UUID | None
    timestamp: datetime
    source: Literal["analysis"]
    payload: TechnicalAnalysisPayload


def _header_strings(headers: Any) -> dict[str, str]:
    return {
        str(key).lower(): value.decode("utf-8") if isinstance(value, bytes) else str(value)
        for key, value in (headers or {}).items()
    }


class JobConsumerAdapter:
    """Bridge a FastStream delivery to the worker's claim/finalize boundary."""

    def __init__(self, worker: Any) -> None:
        self.worker = worker
        self.tracer = trace.get_tracer("traiding.kafka")

    async def handle(self, body: dict[str, Any], message: Any) -> None:
        headers = _header_strings(getattr(message, "headers", {}) or {})
        try:
            command: (
                MarketImportCommand
                | SourceTestCommand
                | TechnicalAnalysisCommand
                | DiagnosticCommand
            )
            if body.get("message_type") == "ImportMarketData":
                command = MarketImportCommand.model_validate(body)
            elif body.get("message_type") == "TestMarketDataSource":
                command = SourceTestCommand.model_validate(body)
            elif body.get("message_type") in {
                "RunTechnicalAnalysis",
                "RunAIAnalysis",
                "RunFullAnalysis",
            }:
                command = TechnicalAnalysisCommand.model_validate(body)
            else:
                command = DiagnosticCommand.model_validate(body)
        except ValidationError:
            # The Kafka offset is the durable resolution for an unrecoverable
            # record. Never log the body: it may contain credentials or raw input.
            count = _record_invalid_command()
            logger.warning(
                "invalid command envelope",
                extra={
                    "event": "invalid_command_envelope",
                    "metric": INVALID_COMMAND_METRIC,
                    "invalid_command_count": count,
                    "trace_id": trace_id_from_headers(headers),
                    **_delivery_position(message),
                },
            )
            await message.ack()
            return

        try:
            with self.tracer.start_as_current_span(
                "kafka.consume",
                context=context_from_headers(headers),
                record_exception=False,
                set_status_on_exception=False,
            ) as span:
                span.set_attribute("messaging.system", "kafka")
                span.set_attribute("messaging.operation", "process")
                try:
                    resolved = await self.worker.process_message(
                        command.model_dump(mode="json", by_alias=True, exclude_unset=True), headers
                    )
                except Exception:
                    span.set_status(trace.StatusCode.ERROR)
                    raise
        except Exception:
            await self._retry_delivery(message)
            raise

        if resolved is None:
            await self._retry_delivery(message)
            return

        await message.ack()

    @staticmethod
    async def _retry_delivery(message: Any) -> None:
        if not isinstance(message, KafkaAckableMessage):
            return
        # FastStream fetches the next record after the handler returns. Rewind
        # before that fetch so a later ack cannot commit past this delivery.
        try:
            await message.nack()
        except IllegalStateError:
            # A revoked partition resumes from its committed offset on its new owner.
            return
        await asyncio.sleep(0.25)


def register_job_consumer(broker: Any, worker: Any, *, topic: str = LEGACY_COMMANDS) -> Any:
    adapter = JobConsumerAdapter(worker)

    @broker.subscriber(  # type: ignore[misc]
        topic,
        group_id=COMMAND_GROUPS[topic],
        ack_policy=AckPolicy.MANUAL,
        auto_offset_reset="earliest",
        max_workers=3 if topic == LEGACY_COMMANDS else 4,
    )
    async def consume(body: dict[str, Any], message: KafkaMessage) -> None:
        try:
            await adapter.handle(body, message)
            return
        except Exception:
            # FastStream logs escaped exceptions. Raise outside the handler so
            # the original failure is absent from the exception chain.
            pass
        failure = (
            "Diagnostic command processing failed"
            if topic == LEGACY_COMMANDS
            else "Job command processing failed"
        )
        raise RuntimeError(failure) from None

    return consume
