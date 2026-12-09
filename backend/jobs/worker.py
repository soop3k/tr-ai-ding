from __future__ import annotations

import asyncio
import os
import socket
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta
from datetime import datetime, timezone as dt_timezone
from typing import Any, Literal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from asgiref.sync import sync_to_async
from opentelemetry import trace

from .application import policy_for
from .models import Inbox, Job, JobAttempt, JobStep, Outbox
from telemetry.propagation import outbox_headers, trace_id_from_headers
from telemetry.runtime import configure_telemetry


CONSUMER_NAME = "worker-system-diagnostics"
FLOW_TIMEOUT_SECONDS = 60
# Leave startup/scheduling margin between the bounded Flow and lease fencing.
LEASE_SECONDS = FLOW_TIMEOUT_SECONDS + 30


@dataclass(frozen=True)
class ClaimedAttempt:
    message_id: uuid.UUID
    job_id: uuid.UUID
    execution_id: uuid.UUID
    generation: int
    attempt_number: int
    attempt_in_generation: int
    mode: str
    correlation_id: uuid.UUID
    trace_id: str
    job_type: str
    command_payload: dict[str, Any]


def _worker_id() -> str:
    return os.getenv("JOB_WORKER_ID", f"{socket.gethostname()}-{os.getpid()}")[:128]


class JobWorker:
    """Poll committed command outbox rows and execute the production Flow."""

    def __init__(self, *, worker_id: str | None = None) -> None:
        configure_telemetry()
        self.worker_id = worker_id or _worker_id()
        self.tracer = trace.get_tracer("traiding.worker")

    def claim(
        self,
        message_id: uuid.UUID,
        *,
        body: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> ClaimedAttempt | Literal[False] | None:
        """Claim work, return False for unresolved work or None for a no-op."""
        now = timezone.now()
        with transaction.atomic():
            outbox = Outbox.objects.select_for_update().filter(message_id=message_id).first()
            if outbox is None or outbox.topic != "system.commands":
                return None
            command_body = body if body is not None else outbox.payload
            command = command_body.get("payload", {})
            job_id = command.get("job_id")
            job = Job.objects.select_for_update().filter(pk=job_id).first()
            # Check the inbox after locking the job so concurrent finalization
            # cannot insert a resolution between the check and claim decision.
            if Inbox.objects.filter(message_id=message_id, consumer_name=CONSUMER_NAME).exists():
                return None
            generation = int(command.get("generation", 0))
            is_current = (
                job is not None
                and job.generation == generation
                and job.active_message_id == message_id
            )
            if is_current and job is not None and job.status == Job.Status.RUNNING:
                # The owner or the lease reaper must durably resolve this delivery.
                return False
            if (
                job is None
                or not is_current
                or job.status not in (Job.Status.PENDING, Job.Status.RETRYING)
            ):
                Inbox.objects.create(
                    message_id=message_id,
                    consumer_name=CONSUMER_NAME,
                    outcome=Inbox.Outcome.IGNORED,
                )
                return None

            execution_id = uuid.uuid4()
            attempt_in_generation = int(command.get("attempt_in_generation", 1))
            attempt_number = job.attempt_count + 1
            JobAttempt.objects.create(
                id=execution_id,
                job=job,
                generation=job.generation,
                attempt_number=attempt_number,
                attempt_in_generation=attempt_in_generation,
                message_id=message_id,
                trigger=(
                    JobAttempt.Trigger.INITIAL
                    if attempt_in_generation == 1 and job.attempt_count == 0
                    else (
                        JobAttempt.Trigger.MANUAL_RETRY
                        if attempt_in_generation == 1
                        else JobAttempt.Trigger.AUTO_RETRY
                    )
                ),
                worker_id=self.worker_id,
                trace_id=trace_id_from_headers(headers or outbox.headers or {}),
            )
            JobStep.objects.create(
                execution_id=execution_id,
                job=job,
                step_id="diagnostic_checksum",
                step_type="PYTHON",
                attempt_number=attempt_number,
                heartbeat_at=now,
                trace_id=trace_id_from_headers(headers or outbox.headers or {}),
            )
            job.status = Job.Status.RUNNING
            job.progress = 10
            job.current_step = "diagnostic_checksum"
            job.started_at = job.started_at or now
            job.heartbeat_at = now
            job.lease_until = now + timedelta(seconds=LEASE_SECONDS)
            job.worker_id = self.worker_id
            job.active_execution_id = execution_id
            job.attempt_count = attempt_number
            job.save(
                update_fields=[
                    "status",
                    "progress",
                    "current_step",
                    "started_at",
                    "heartbeat_at",
                    "lease_until",
                    "worker_id",
                    "active_execution_id",
                    "attempt_count",
                    "updated_at",
                ]
            )
            outbox.attempts = F("attempts") + 1
            outbox.claimed_at = now
            outbox.lease_until = job.lease_until
            outbox.save(update_fields=["attempts", "claimed_at", "lease_until"])
            return ClaimedAttempt(
                message_id=message_id,
                job_id=job.id,
                execution_id=execution_id,
                generation=job.generation,
                attempt_number=attempt_number,
                attempt_in_generation=attempt_in_generation,
                mode=str(command.get("mode", "SUCCESS")),
                correlation_id=job.correlation_id,
                trace_id=trace_id_from_headers(headers or outbox.headers or {}),
                job_type=job.job_type,
                command_payload=dict(command),
            )

    async def process_message(
        self, body: dict[str, Any], headers: dict[str, str] | None = None
    ) -> bool | None:
        """Process a Kafka body, returning None when it still needs resolution."""
        claimed = await sync_to_async(self.claim, thread_sensitive=True)(
            uuid.UUID(str(body["message_id"])), body=body, headers=headers
        )
        if claimed is None:
            return False
        if claimed is False:
            return None
        with self.tracer.start_as_current_span(
            "worker.process", record_exception=False, set_status_on_exception=False
        ) as span:
            span.set_attribute("job.type", "SYSTEM_DIAGNOSTIC")
            span.set_attribute("job.attempt", claimed.attempt_number)
            started = time.monotonic()
            mode = (
                "DIAGNOSTIC_SIMULATED_FAILURE"
                if claimed.mode == "FAILURE_ALWAYS"
                or (claimed.mode == "FAILURE_ONCE" and claimed.attempt_in_generation == 1)
                else "DIAGNOSTIC"
            )
            try:
                if claimed.job_type == "MARKET_IMPORT":
                    outcome = await self._run_market_import(claimed)
                else:
                    outcome = await self._run_flow(
                        mode, trace_id=claimed.trace_id, correlation_id=str(claimed.correlation_id)
                    )
            except Exception:
                outcome = {"status": "FAILED", "error_code": "FLOW_STEP_FAILED"}
            duration_ms = int((time.monotonic() - started) * 1000)
            try:
                if outcome.get("status") == "SUCCEEDED":
                    result = (
                        {key: str(value) for key, value in outcome.items() if key != "status"}
                        if claimed.job_type == "MARKET_IMPORT"
                        else None
                    )
                    if result is None:
                        from diagnostics.flow import EXPECTED_CHECKSUM

                        result = {"check": "SHA256", "checksum": EXPECTED_CHECKSUM}
                    finalized = await sync_to_async(self.finalize_success, thread_sensitive=True)(
                        claimed,
                        result,
                        step_result=outcome,
                        duration_ms=duration_ms,
                    )
                else:
                    finalized = await sync_to_async(self.finalize_failure, thread_sensitive=True)(
                        claimed,
                        str(outcome.get("error_code") or "FLOW_STEP_FAILED"),
                        step_result=outcome,
                        duration_ms=duration_ms,
                    )
            except Exception:
                span.set_status(trace.StatusCode.ERROR)
                raise
        return True if finalized else None

    def run_once(self) -> bool:
        command = (
            Outbox.objects.filter(topic="system.commands", claimed_at__isnull=True)
            .order_by("created_at", "message_id")
            .first()
        )
        if command is None:
            return False
        claimed = self.claim(command.message_id)
        if claimed is None or claimed is False:
            return True
        started = time.monotonic()
        mode = (
            "DIAGNOSTIC_SIMULATED_FAILURE"
            if (
                claimed.mode == "FAILURE_ALWAYS"
                or (claimed.mode == "FAILURE_ONCE" and claimed.attempt_in_generation == 1)
            )
            else "DIAGNOSTIC"
        )
        try:
            outcome = asyncio.run(
                self._run_flow(
                    mode,
                    trace_id=claimed.trace_id,
                    correlation_id=str(claimed.correlation_id),
                )
            )
        except Exception:
            outcome = {"status": "FAILED", "error_code": "FLOW_STEP_FAILED"}
        duration_ms = int((time.monotonic() - started) * 1000)
        if outcome.get("status") == "SUCCEEDED":
            from diagnostics.flow import EXPECTED_CHECKSUM

            return self.finalize_success(
                claimed,
                {"check": "SHA256", "checksum": EXPECTED_CHECKSUM},
                step_result=outcome,
                duration_ms=duration_ms,
            )
        return self.finalize_failure(
            claimed,
            str(outcome.get("error_code") or "FLOW_STEP_FAILED"),
            step_result=outcome,
            duration_ms=duration_ms,
        )

    async def _run_flow(
        self, command: str, *, trace_id: str, correlation_id: str
    ) -> dict[str, Any]:
        from diagnostics.flow import execute_diagnostic

        outcome = await execute_diagnostic(
            command,
            trace_id=trace_id,
            correlation_id=correlation_id,
            timeout_seconds=FLOW_TIMEOUT_SECONDS,
        )
        return {
            key: value
            for key, value in {
                "status": outcome.status,
                "step": outcome.step,
                "error_code": outcome.error_code,
                "check": outcome.check,
                "checksum": outcome.checksum,
            }.items()
            if value is not None
        }

    async def _run_market_import(self, claimed: ClaimedAttempt) -> dict[str, Any]:
        return await sync_to_async(self._run_market_import_sync, thread_sensitive=True)(claimed)

    def _run_market_import_sync(self, claimed: ClaimedAttempt) -> dict[str, Any]:
        from market_data.models import ImportRun
        from market_data.provider_port import (
            Adjustment,
            DataRequest,
            Feed,
            Instrument as ProviderInstrument,
        )
        from market_data.provider_port import InstrumentType, Interval
        from market_data.providers.alpaca import AlpacaStockHistoricalAdapter
        from market_data.service import MarketDataService

        run = ImportRun.objects.select_related("instrument").get(job_id=claimed.job_id)
        payload = claimed.command_payload
        start = (
            datetime.fromisoformat(str(payload.get("from") or payload.get("from_")))
            if payload.get("from") or payload.get("from_")
            else datetime.now(dt_timezone.utc) - timedelta(days=30)
        )
        end = (
            datetime.fromisoformat(str(payload["to"]))
            if payload.get("to")
            else datetime.now(dt_timezone.utc)
        )
        instrument_type = InstrumentType(run.instrument.instrument_type)
        request = DataRequest(
            instrument=ProviderInstrument(
                run.instrument.ticker,
                run.instrument.exchange,
                instrument_type,
                run.instrument.currency,
                run.instrument.timezone,
            ),
            interval=Interval(run.interval),
            start=start.astimezone(dt_timezone.utc),
            end=end.astimezone(dt_timezone.utc),
            feed=Feed(run.feed),
            adjustment=Adjustment(run.adjustment),
        )
        adapter = AlpacaStockHistoricalAdapter(feed=request.feed)
        service = MarketDataService([adapter])
        route = service.select_route(request)
        result = route.provider.historical_bars(request)
        summary = service.upsert_candles(run.instrument, run.interval, result)
        service.finalize_import_run(
            run,
            inserted=summary.inserted,
            updated=summary.updated,
            actual_from=result.candles[0].open_time if result.candles else None,
            actual_to=result.candles[-1].close_time if result.candles else None,
            selected_route=route.as_dict(),
        )
        return {
            "status": "SUCCEEDED",
            "inserted": str(summary.inserted),
            "updated": str(summary.updated),
            "candles": str(len(result.candles)),
        }

    def heartbeat(self, claimed: ClaimedAttempt) -> bool:
        """Renew an active attempt without extending it beyond its flow deadline."""
        now = timezone.now()
        with transaction.atomic():
            job = Job.objects.select_for_update().filter(pk=claimed.job_id).first()
            if job is None or not self._owns(job, claimed):
                return False
            attempt = JobAttempt.objects.filter(
                pk=claimed.execution_id, status=JobAttempt.Status.RUNNING
            ).first()
            if attempt is None:
                return False
            deadline = attempt.started_at + timedelta(seconds=FLOW_TIMEOUT_SECONDS)
            lease_until = min(now + timedelta(seconds=LEASE_SECONDS), deadline)
            if lease_until <= now:
                return False
            job.heartbeat_at = now
            job.lease_until = lease_until
            job.save(update_fields=["heartbeat_at", "lease_until", "updated_at"])
            JobAttempt.objects.filter(pk=attempt.pk).update(heartbeat_at=now)
            JobStep.objects.filter(execution_id=attempt.pk, status=JobStep.Status.RUNNING).update(
                heartbeat_at=now
            )
            return True

    def finalize_success(
        self,
        claimed: ClaimedAttempt,
        result: dict[str, str],
        *,
        step_result: dict[str, Any] | None = None,
        duration_ms: int = 0,
    ) -> bool:
        now = timezone.now()
        with transaction.atomic():
            job = Job.objects.select_for_update().filter(pk=claimed.job_id).first()
            if job is None or not self._owns(job, claimed):
                return False
            JobAttempt.objects.filter(pk=claimed.execution_id).update(
                status=JobAttempt.Status.COMPLETED,
                finished_at=now,
                heartbeat_at=now,
                duration_ms=max(duration_ms, 0),
            )
            JobStep.objects.filter(
                execution_id=claimed.execution_id, status=JobStep.Status.RUNNING
            ).update(
                status=JobStep.Status.COMPLETED,
                finished_at=now,
                heartbeat_at=now,
                result=step_result or result,
            )
            job.status = Job.Status.COMPLETED
            job.progress = 100
            job.result = result
            job.finished_at = now
            job.heartbeat_at = None
            job.lease_until = None
            job.active_execution_id = None
            job.error_code = None
            job.error_message = None
            job.save(
                update_fields=[
                    "status",
                    "progress",
                    "result",
                    "finished_at",
                    "heartbeat_at",
                    "lease_until",
                    "active_execution_id",
                    "error_code",
                    "error_message",
                    "updated_at",
                ]
            )
            Inbox.objects.create(
                message_id=claimed.message_id,
                consumer_name=CONSUMER_NAME,
                outcome=Inbox.Outcome.COMPLETED,
            )
            self._terminal_event(job, claimed, "SystemDiagnosticCompleted", result, now)
            return True

    def finalize_failure(
        self,
        claimed: ClaimedAttempt,
        error_code: str,
        *,
        step_result: dict[str, Any] | None = None,
        duration_ms: int = 0,
    ) -> bool:
        now = timezone.now()
        with transaction.atomic():
            job = Job.objects.select_for_update().filter(pk=claimed.job_id).first()
            if job is None or not self._owns(job, claimed):
                return False
            if job.job_type == "MARKET_IMPORT":
                from market_data.models import ImportRun

                ImportRun.objects.filter(job=job).update(
                    status=ImportRun.Status.FAILED,
                    finished_at=now,
                    issues=[error_code[:64]],
                )
            JobAttempt.objects.filter(pk=claimed.execution_id).update(
                status=JobAttempt.Status.FAILED,
                finished_at=now,
                heartbeat_at=now,
                error_code=error_code[:64],
                error_message="Diagnostic Flow failed"[:512],
                duration_ms=max(duration_ms, 0),
            )
            JobStep.objects.filter(
                execution_id=claimed.execution_id, status=JobStep.Status.RUNNING
            ).update(
                status=JobStep.Status.FAILED,
                finished_at=now,
                heartbeat_at=now,
                error_code=error_code[:64],
                error_message="Diagnostic Flow failed",
                result=step_result,
            )
            if claimed.attempt_in_generation < policy_for(job.job_type).max_attempts:
                next_message_id = uuid.uuid4()
                next_attempt = claimed.attempt_in_generation + 1
                job.status = Job.Status.RETRYING
                job.progress = 0
                job.current_step = None
                job.active_message_id = next_message_id
                job.active_execution_id = None
                job.heartbeat_at = None
                job.lease_until = None
                job.error_code = error_code[:64]
                job.error_message = "Diagnostic Flow failed"
                job.save(
                    update_fields=[
                        "status",
                        "progress",
                        "current_step",
                        "active_message_id",
                        "active_execution_id",
                        "heartbeat_at",
                        "lease_until",
                        "error_code",
                        "error_message",
                        "updated_at",
                    ]
                )
                command_type = (
                    "ImportMarketData" if job.job_type == "MARKET_IMPORT" else "RunSystemDiagnostic"
                )
                command_source = "market-data" if job.job_type == "MARKET_IMPORT" else "system"
                command_payload = (
                    {**job.payload}
                    if job.job_type == "MARKET_IMPORT"
                    else {"mode": job.payload["mode"]}
                )
                Outbox.objects.create(
                    message_id=next_message_id,
                    topic="system.commands",
                    message_key=str(job.id),
                    payload={
                        "message_id": str(next_message_id),
                        "message_type": command_type,
                        "message_kind": "COMMAND",
                        "schema_version": 1,
                        "correlation_id": str(job.correlation_id),
                        "causation_id": str(claimed.message_id),
                        "timestamp": timezone.now().isoformat(),
                        "source": command_source,
                        "payload": {
                            "job_id": str(job.id),
                            "generation": job.generation,
                            "attempt_in_generation": next_attempt,
                            **command_payload,
                        },
                    },
                    headers=outbox_headers(str(job.correlation_id)),
                )
                Inbox.objects.create(
                    message_id=claimed.message_id,
                    consumer_name=CONSUMER_NAME,
                    outcome=Inbox.Outcome.RETRIED,
                )
                return True
            job.status = Job.Status.FAILED
            job.finished_at = now
            job.heartbeat_at = None
            job.lease_until = None
            job.active_execution_id = None
            job.error_code = error_code[:64]
            job.error_message = "Diagnostic Flow failed"
            job.save(
                update_fields=[
                    "status",
                    "finished_at",
                    "heartbeat_at",
                    "lease_until",
                    "active_execution_id",
                    "error_code",
                    "error_message",
                    "updated_at",
                ]
            )
            Inbox.objects.create(
                message_id=claimed.message_id,
                consumer_name=CONSUMER_NAME,
                outcome=Inbox.Outcome.FAILED,
            )
            self._terminal_event(job, claimed, "SystemDiagnosticFailed", None, now, error_code)
            return True

    @staticmethod
    def _owns(job: Job | None, claimed: ClaimedAttempt) -> bool:
        return bool(
            job
            and job.generation == claimed.generation
            and job.active_execution_id == claimed.execution_id
            and job.active_message_id == claimed.message_id
            and job.status == Job.Status.RUNNING
            and job.lease_until is not None
            and job.lease_until > timezone.now()
        )

    @staticmethod
    def _terminal_event(
        job: Job,
        claimed: ClaimedAttempt,
        message_type: str,
        result: dict[str, str] | None,
        now: Any,
        error_code: str | None = None,
    ) -> None:
        event_id = uuid.uuid4()
        payload: dict[str, Any] = {
            "message_id": str(event_id),
            "message_type": message_type,
            "message_kind": "EVENT",
            "schema_version": 1,
            "correlation_id": str(job.correlation_id),
            "causation_id": str(claimed.message_id),
            "timestamp": timezone.now().isoformat(),
            "source": "system",
            "payload": {
                "job_id": str(job.id),
                "generation": job.generation,
                "execution_id": str(claimed.execution_id),
            },
        }
        if result is not None:
            payload["payload"]["result"] = result
        if error_code is not None:
            payload["payload"]["error_code"] = error_code
        Outbox.objects.create(
            message_id=event_id,
            topic="system.events",
            message_key=str(job.id),
            payload=payload,
            headers=outbox_headers(str(job.correlation_id)),
            published_at=None,
        )
