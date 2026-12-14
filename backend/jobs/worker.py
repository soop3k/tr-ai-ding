from __future__ import annotations

import asyncio
import os
import socket
import time
import uuid
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Literal

from django.db import transaction
from django.db.models import F
from django.utils import timezone
from asgiref.sync import sync_to_async
from opentelemetry import trace

from .admission import has_job_capacity
from .application import AI_ANALYSIS_TYPES, enqueue_job_command, policy_for
from .retry import MARKET_TRANSIENT_ERRORS, analysis_can_retry
from .command_routing import COMMAND_TOPICS, LEGACY_COMMANDS, job_command_route
from .consumer_identity import CONSUMER_NAME as CONSUMER_NAME
from .models import Inbox, Job, JobAttempt, JobStep, Outbox
from market_data.import_flow import (
    FetchedMarketImport,
    MARKET_IMPORT_STEP,
    MarketImportFailure,
    fetch_market_import,
)
from market_data.analysis_port import AnalysisAcquisitionError
from market_data.import_job import (
    load_import_request,
    persist_fetched_import,
    resolve_failed_import_run,
    start_import_run,
)
from market_data.provider_port import CapabilityError, ProviderErrorCode
from market_data.source_test_flow import (
    SOURCE_TEST_STEP,
    SourceTestObservation,
    execute_source_test,
    load_source_test_feed,
    persist_source_observation,
)
from telemetry.propagation import outbox_headers, trace_id_from_headers
from technical_analysis.application import (
    TECHNICAL_CALCULATION_STEP,
    TECHNICAL_INPUT_STEP,
    TechnicalInputLimitExceeded,
)
from telemetry.runtime import configure_telemetry


FLOW_TIMEOUT_SECONDS = 60
# Leave startup/scheduling margin between the bounded Flow and lease fencing.
LEASE_SECONDS = FLOW_TIMEOUT_SECONDS + 30
MARKET_FINALIZATION_GRACE_SECONDS = 15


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
    headers: dict[str, str]


def _worker_id() -> str:
    return os.getenv("JOB_WORKER_ID", f"{socket.gethostname()}-{os.getpid()}")[:128]


class JobWorker:
    """Poll committed command outbox rows and execute the production Flow."""

    def __init__(self, *, worker_id: str | None = None, command_topic: str | None = None) -> None:
        configure_telemetry()
        if command_topic is not None and command_topic not in COMMAND_TOPICS:
            raise ValueError("Invalid worker command topic")
        self.command_topic = command_topic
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
        with transaction.atomic():
            outbox = Outbox.objects.select_for_update().filter(message_id=message_id).first()
            if (
                outbox is None
                or outbox.topic not in COMMAND_TOPICS
                or (self.command_topic is not None and outbox.topic != self.command_topic)
            ):
                return None
            command_body = outbox.payload
            command = command_body.get("payload", {})
            if body is not None and (
                body.get("message_type") != command_body["message_type"]
                or any(
                    str(body.get("payload", {}).get(key)) != str(command.get(key))
                    for key in ("job_id", "generation", "attempt_in_generation")
                )
            ):
                # A nonmatching delivery cannot consume the persisted command.
                return None
            job_id = command.get("job_id")
            job = Job.objects.select_for_update().filter(pk=job_id).first()
            if job is not None and outbox.topic != LEGACY_COMMANDS:
                _, _, expected_topic = job_command_route(job.job_type, split=True)
                if outbox.topic != expected_topic:
                    return None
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

            now = timezone.now()
            if not has_job_capacity(job.job_type, now):
                # Leave the current message unresolved and do not consume an attempt.
                return False
            execution_id = uuid.uuid4()
            is_market = job.job_type == "MARKET_IMPORT"
            step_id = {
                "MARKET_IMPORT": MARKET_IMPORT_STEP,
                "SOURCE_TEST": SOURCE_TEST_STEP,
                "TECHNICAL_ANALYSIS": TECHNICAL_INPUT_STEP,
                "AI_ANALYSIS": "analysis_execution",
                "FULL_ANALYSIS": "analysis_execution",
            }.get(job.job_type, "diagnostic_checksum")
            command_headers = headers or outbox.headers or {}
            trace_id = trace_id_from_headers(command_headers)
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
                trace_id=trace_id,
            )
            JobStep.objects.create(
                execution_id=execution_id,
                job=job,
                step_id=step_id,
                step_type="PYTHON",
                attempt_number=attempt_number,
                heartbeat_at=now,
                trace_id=trace_id,
            )
            job.status = Job.Status.RUNNING
            job.progress = 10
            job.current_step = step_id
            job.started_at = job.started_at or now
            job.heartbeat_at = now
            job.lease_until = now + timedelta(
                seconds=(
                    policy_for(job.job_type).lease_seconds
                    if job.job_type in AI_ANALYSIS_TYPES | {"MARKET_IMPORT", "TECHNICAL_ANALYSIS"}
                    else LEASE_SECONDS
                )
            )
            if is_market:
                start_import_run(job.id, now)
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
                trace_id=trace_id,
                job_type=job.job_type,
                headers=command_headers,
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
            span.set_attribute("job.type", claimed.job_type)
            span.set_attribute("job.attempt", claimed.attempt_number)
            started = time.monotonic()
            if claimed.job_type == "MARKET_IMPORT":
                return await self._process_market_import(claimed, started)
            if claimed.job_type == "SOURCE_TEST":
                return await self._process_source_test(claimed, started)
            if claimed.job_type == "TECHNICAL_ANALYSIS":
                return await self._process_technical_analysis(claimed, started)
            if claimed.job_type in AI_ANALYSIS_TYPES:
                return await self._process_ai_analysis(claimed, started)
            mode = (
                "DIAGNOSTIC_SIMULATED_FAILURE"
                if claimed.mode == "FAILURE_ALWAYS"
                or (claimed.mode == "FAILURE_ONCE" and claimed.attempt_in_generation == 1)
                else "DIAGNOSTIC"
            )
            try:
                outcome = await self._run_flow(
                    mode, trace_id=claimed.trace_id, correlation_id=str(claimed.correlation_id)
                )
            except Exception:
                outcome = {"status": "FAILED", "error_code": "FLOW_STEP_FAILED"}
            duration_ms = int((time.monotonic() - started) * 1000)
            try:
                if outcome.get("status") == "SUCCEEDED":
                    from diagnostics.flow import EXPECTED_CHECKSUM

                    result: dict[str, object] = {"check": "SHA256", "checksum": EXPECTED_CHECKSUM}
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
            Outbox.objects.filter(
                topic=LEGACY_COMMANDS,
                claimed_at__isnull=True,
                payload__message_type="RunSystemDiagnostic",
            )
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

    async def _process_technical_analysis(
        self, claimed: ClaimedAttempt, started: float
    ) -> bool | None:
        acquisition_failure = None
        try:
            from technical_analysis.flow import execute_technical_flow

            result = await execute_technical_flow(
                claimed.job_id,
                execution_id=claimed.execution_id,
                generation=claimed.generation,
                timeout_seconds=110,
            )
        except TechnicalInputLimitExceeded:
            error_code = "TECHNICAL_INPUT_LIMIT_EXCEEDED"
        except AnalysisAcquisitionError as error:
            error_code = error.code
            acquisition_failure = MarketImportFailure(
                error.code, retry_after_seconds=error.retry_after_seconds
            )
        except TimeoutError:
            error_code = "FLOW_STEP_TIMEOUT"
        except Exception:
            error_code = "FLOW_STEP_FAILED"
        else:
            finalized = await sync_to_async(self.finalize_success, thread_sensitive=True)(
                claimed,
                result,
                step_result={"step": TECHNICAL_CALCULATION_STEP, **result},
                duration_ms=int((time.monotonic() - started) * 1000),
            )
            return True if finalized else None
        finalized = await sync_to_async(self.finalize_failure, thread_sensitive=True)(
            claimed,
            error_code,
            duration_ms=int((time.monotonic() - started) * 1000),
            import_failure=acquisition_failure,
        )
        return True if finalized else None

    async def _process_ai_analysis(self, claimed: ClaimedAttempt, started: float) -> bool | None:
        from analysis.flow import AnalysisExecution, AnalysisFlowFailure, execute_analysis_flow

        retryable_model_failure = False
        try:
            result = await execute_analysis_flow(
                AnalysisExecution(
                    claimed.job_id,
                    claimed.execution_id,
                    claimed.generation,
                    claimed.attempt_number,
                    claimed.trace_id,
                ),
                full=claimed.job_type == "FULL_ANALYSIS",
                timeout_seconds=policy_for(claimed.job_type).timeout_seconds,
            )
        except AnalysisFlowFailure as error:
            error_code = str(error)
            retryable_model_failure = error.retryable
        except TimeoutError:
            error_code = "FLOW_STEP_TIMEOUT"
        except Exception:
            error_code = "FLOW_STEP_FAILED"
        else:
            finalized = await sync_to_async(self.finalize_success, thread_sensitive=True)(
                claimed,
                result,
                duration_ms=int((time.monotonic() - started) * 1000),
            )
            return True if finalized else None

        finalized = await sync_to_async(self.finalize_failure, thread_sensitive=True)(
            claimed,
            error_code,
            duration_ms=int((time.monotonic() - started) * 1000),
            retryable_model_failure=retryable_model_failure,
        )
        return True if finalized else None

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

    async def _process_market_import(self, claimed: ClaimedAttempt, started: float) -> bool | None:
        try:
            outcome = await self._run_market_import(claimed)
        except CapabilityError as error:
            outcome = MarketImportFailure(error.code.value)
        except TimeoutError:
            outcome = MarketImportFailure("FLOW_STEP_TIMEOUT")
        duration_ms = int((time.monotonic() - started) * 1000)
        if isinstance(outcome, FetchedMarketImport):
            finalized = await sync_to_async(self.finalize_success, thread_sensitive=True)(
                claimed, {}, duration_ms=duration_ms, fetched=outcome
            )
        else:
            finalized = await sync_to_async(self.finalize_failure, thread_sensitive=True)(
                claimed, outcome.code, duration_ms=duration_ms, import_failure=outcome
            )
        return True if finalized else None

    async def _run_market_import(
        self, claimed: ClaimedAttempt
    ) -> FetchedMarketImport | MarketImportFailure:
        policy = policy_for(claimed.job_type)
        async with asyncio.timeout(policy.timeout_seconds):
            request = await sync_to_async(load_import_request, thread_sensitive=True)(
                claimed.job_id
            )
            fetch = asyncio.create_task(fetch_market_import(request))
            try:
                while True:
                    completed, _ = await asyncio.wait({fetch}, timeout=policy.heartbeat_seconds)
                    if completed:
                        return fetch.result()
                    if not await sync_to_async(self.heartbeat, thread_sensitive=True)(claimed):
                        return MarketImportFailure("LEASE_EXPIRED")
            finally:
                if not fetch.done():
                    fetch.cancel()
                    try:
                        await fetch
                    except asyncio.CancelledError:
                        pass

    async def _process_source_test(self, claimed: ClaimedAttempt, started: float) -> bool | None:
        observation = None
        error_code = None
        try:
            async with asyncio.timeout(policy_for(claimed.job_type).timeout_seconds):
                job = await Job.objects.aget(pk=claimed.job_id)
                feed = load_source_test_feed(job.payload)
                observation = await execute_source_test(feed)
        except ValueError:
            error_code = "DATA_INCOMPATIBLE"
        except TimeoutError:
            error_code = "FLOW_STEP_TIMEOUT"
        duration_ms = int((time.monotonic() - started) * 1000)
        if observation is not None and observation.error_code is None:
            finalized = await sync_to_async(self.finalize_success, thread_sensitive=True)(
                claimed, observation.payload(), duration_ms=duration_ms, observation=observation
            )
        else:
            finalized = await sync_to_async(self.finalize_failure, thread_sensitive=True)(
                claimed,
                error_code or (observation and observation.error_code) or "FLOW_STEP_FAILED",
                duration_ms=duration_ms,
                observation=observation,
            )
        return True if finalized else None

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
            is_market = job.job_type == "MARKET_IMPORT"
            policy = policy_for(job.job_type)
            timeout = (
                policy.timeout_seconds + MARKET_FINALIZATION_GRACE_SECONDS
                if is_market
                else FLOW_TIMEOUT_SECONDS
            )
            deadline = attempt.started_at + timedelta(seconds=timeout)
            lease = policy.lease_seconds if is_market else LEASE_SECONDS
            lease_until = min(now + timedelta(seconds=lease), deadline)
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
        result: dict[str, object],
        *,
        step_result: dict[str, Any] | None = None,
        duration_ms: int = 0,
        fetched: FetchedMarketImport | None = None,
        observation: SourceTestObservation | None = None,
    ) -> bool:
        now = timezone.now()
        with transaction.atomic():
            job = Job.objects.select_for_update().filter(pk=claimed.job_id).first()
            if job is None or not self._owns(job, claimed):
                return False
            is_market = job.job_type == "MARKET_IMPORT"
            if is_market:
                if fetched is None:
                    return False
                result = persist_fetched_import(job.id, fetched)
            if job.job_type == "SOURCE_TEST":
                if observation is None:
                    return False
                persist_source_observation(observation)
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
            self._terminal_event(
                job,
                claimed,
                {
                    "MARKET_IMPORT": "MarketImportCompleted",
                    "SOURCE_TEST": "SourceTestCompleted",
                    "TECHNICAL_ANALYSIS": "TechnicalAnalysisCompleted",
                    "AI_ANALYSIS": "AIAnalysisCompleted",
                    "FULL_ANALYSIS": "FullAnalysisCompleted",
                }.get(job.job_type, "SystemDiagnosticCompleted"),
                result,
                now,
            )
            return True

    def finalize_failure(
        self,
        claimed: ClaimedAttempt,
        error_code: str,
        *,
        step_result: dict[str, Any] | None = None,
        duration_ms: int = 0,
        observation: SourceTestObservation | None = None,
        import_failure: MarketImportFailure | None = None,
        retryable_model_failure: bool = False,
    ) -> bool:
        now = timezone.now()
        with transaction.atomic():
            job = Job.objects.select_for_update().filter(pk=claimed.job_id).first()
            if job is None or not self._owns(job, claimed):
                return False
            is_market = job.job_type == "MARKET_IMPORT"
            message = {
                "MARKET_IMPORT": "Market import Flow failed",
                "SOURCE_TEST": "Source test Flow failed",
                "TECHNICAL_ANALYSIS": "Technical analysis Flow failed",
                "AI_ANALYSIS": "AI analysis Flow failed",
                "FULL_ANALYSIS": "Full analysis Flow failed",
            }.get(job.job_type, "Diagnostic Flow failed")
            will_retry = claimed.attempt_in_generation < policy_for(job.job_type).max_attempts and (
                (not is_market and import_failure is None) or error_code in MARKET_TRANSIENT_ERRORS
            )
            if job.job_type in AI_ANALYSIS_TYPES:
                will_retry = will_retry and analysis_can_retry(error_code, retryable_model_failure)
            if (
                job.job_type == "TECHNICAL_ANALYSIS"
                and error_code == "TECHNICAL_INPUT_LIMIT_EXCEEDED"
            ):
                from technical_analysis.application import MAX_INPUT_CANDLES

                will_retry = False
                message = f"Select a shorter range (maximum {MAX_INPUT_CANDLES} closed candles)"
            if is_market:
                resolve_failed_import_run(
                    job.id,
                    now=now,
                    error_code=error_code,
                    will_retry=will_retry,
                    fallback_decisions=import_failure.fallback_decisions if import_failure else (),
                )
            if job.job_type == "SOURCE_TEST" and observation is not None:
                persist_source_observation(observation)
                step_result = observation.payload()
            if job.job_type == "TECHNICAL_ANALYSIS" and not will_retry:
                from technical_analysis.models import AnalysisRun

                AnalysisRun.objects.filter(job=job).update(
                    status=AnalysisRun.Status.FAILED, finished_at=now
                )
            JobAttempt.objects.filter(pk=claimed.execution_id).update(
                status=JobAttempt.Status.FAILED,
                finished_at=now,
                heartbeat_at=now,
                error_code=error_code[:64],
                error_message=message,
                duration_ms=max(duration_ms, 0),
            )
            JobStep.objects.filter(
                execution_id=claimed.execution_id, status=JobStep.Status.RUNNING
            ).update(
                status=JobStep.Status.FAILED,
                finished_at=now,
                heartbeat_at=now,
                error_code=error_code[:64],
                error_message=message,
                result=step_result,
            )
            if will_retry:
                retry_after = (
                    import_failure.retry_after_seconds
                    if import_failure is not None
                    else observation.retry_after_seconds
                    if observation is not None
                    else None
                )
                if error_code == ProviderErrorCode.RATE_LIMITED.value and retry_after is None:
                    retry_after = 5 * claimed.attempt_in_generation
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
                job.error_message = message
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
                enqueue_job_command(
                    job,
                    attempt=next_attempt,
                    causation_id=claimed.message_id,
                    headers=claimed.headers if is_market else None,
                    not_before=now + timedelta(seconds=retry_after) if retry_after else None,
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
            job.error_message = message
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
            self._terminal_event(
                job,
                claimed,
                {
                    "MARKET_IMPORT": "MarketImportFailed",
                    "SOURCE_TEST": "SourceTestFailed",
                    "TECHNICAL_ANALYSIS": "TechnicalAnalysisFailed",
                    "AI_ANALYSIS": "AIAnalysisFailed",
                    "FULL_ANALYSIS": "FullAnalysisFailed",
                }.get(job.job_type, "SystemDiagnosticFailed"),
                None,
                now,
                error_code,
            )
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
        result: dict[str, object] | None,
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
            "source": "system" if job.job_type == "SYSTEM_DIAGNOSTIC" else "market-data",
            "payload": {
                "job_id": str(job.id),
                "generation": job.generation,
                "execution_id": str(claimed.execution_id),
            },
        }
        if result is not None:
            if job.job_type == "MARKET_IMPORT":
                payload["payload"]["result_ref"] = result["import_id"]
            elif job.job_type == "SOURCE_TEST":
                payload["payload"]["result_ref"] = str(job.id)
            else:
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
