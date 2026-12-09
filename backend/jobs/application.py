from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from django.utils import timezone

from django.db import transaction

from .models import Job, Outbox, RetryRequest
from telemetry.propagation import outbox_headers


MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class JobTypePolicy:
    """Validated execution policy owned by the job registry."""

    job_type: str
    timeout_seconds: int = 60
    max_attempts: int = MAX_ATTEMPTS
    heartbeat_seconds: int = 10
    lease_seconds: int = 40

    def __post_init__(self) -> None:
        if not self.job_type or self.timeout_seconds <= 0 or self.max_attempts < 1:
            raise ValueError("invalid job policy")
        if self.heartbeat_seconds <= 0 or self.lease_seconds <= self.heartbeat_seconds:
            raise ValueError("lease must be longer than heartbeat")


JOB_REGISTRY: dict[str, JobTypePolicy] = {
    "SYSTEM_DIAGNOSTIC": JobTypePolicy("SYSTEM_DIAGNOSTIC"),
    "MARKET_IMPORT": JobTypePolicy("MARKET_IMPORT", timeout_seconds=300, lease_seconds=360),
}


def policy_for(job_type: str) -> JobTypePolicy:
    try:
        return JOB_REGISTRY[job_type]
    except KeyError as exc:
        raise ValueError(f"unsupported job type: {job_type}") from exc


@dataclass(frozen=True)
class AcceptedJob:
    job: Job
    replay: bool
    response: dict[str, object] | None = None


def request_hash(mode: str) -> str:
    canonical = json.dumps({"mode": mode}, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def market_import_request_hash(payload: dict[str, object]) -> str:
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@transaction.atomic
def accept_market_import(*, payload: dict[str, object], idempotency_key: uuid.UUID) -> AcceptedJob:
    """Accept a validated import command without performing provider I/O."""
    from market_data.models import ImportRun, Instrument

    instrument_id = payload.get("instrument_id")
    instrument = Instrument.objects.filter(pk=instrument_id).first()
    if instrument is None:
        raise LookupError("instrument-not-found")
    digest = market_import_request_hash(payload)
    existing = (
        Job.objects.select_for_update().filter(request_idempotency_key=idempotency_key).first()
    )
    if existing is not None:
        if existing.request_hash != digest:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(existing, replay=True)

    message_id = uuid.uuid4()
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        status=Job.Status.PENDING,
        payload=payload,
        correlation_id=uuid.uuid4(),
        active_message_id=message_id,
        request_idempotency_key=idempotency_key,
        request_hash=digest,
        config_snapshot={"max_attempts": MAX_ATTEMPTS, "market_import": payload},
    )
    requested_from = payload.get("from")
    requested_to = payload.get("to")
    if isinstance(requested_from, str):
        requested_from = datetime.fromisoformat(requested_from)
    if isinstance(requested_to, str):
        requested_to = datetime.fromisoformat(requested_to)
    ImportRun.objects.create(
        job=job,
        instrument=instrument,
        interval=str(payload["interval"]),
        provider=str(payload.get("provider", "ALPACA")),
        feed=str(payload.get("feed", "iex")),
        adjustment=str(payload.get("adjustment", "raw")),
        requested_from=requested_from,
        requested_to=requested_to,
        selected_route={
            "provider": payload.get("provider", "ALPACA"),
            "feed": payload.get("feed", "iex"),
            "adjustment": payload.get("adjustment", "raw"),
        },
    )
    Outbox.objects.create(
        message_id=message_id,
        topic="system.commands",
        message_key=str(job.id),
        payload={
            "message_id": str(message_id),
            "message_type": "ImportMarketData",
            "message_kind": "COMMAND",
            "schema_version": 1,
            "correlation_id": str(job.correlation_id),
            "causation_id": None,
            "timestamp": timezone.now().isoformat(),
            "source": "market-data",
            "payload": {
                "job_id": str(job.id),
                "generation": job.generation,
                "attempt_in_generation": 1,
                **payload,
            },
        },
        headers=outbox_headers(str(job.correlation_id)),
    )
    return AcceptedJob(job, replay=False)


@transaction.atomic
def accept_diagnostic(*, mode: str, idempotency_key: uuid.UUID) -> AcceptedJob:
    digest = request_hash(mode)
    existing = (
        Job.objects.select_for_update().filter(request_idempotency_key=idempotency_key).first()
    )
    if existing is not None:
        if existing.request_hash != digest:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(existing, replay=True)

    message_id = uuid.uuid4()
    job = Job.objects.create(
        job_type="SYSTEM_DIAGNOSTIC",
        status=Job.Status.PENDING,
        payload={"mode": mode},
        correlation_id=uuid.uuid4(),
        active_message_id=message_id,
        request_idempotency_key=idempotency_key,
        request_hash=digest,
        config_snapshot={"max_attempts": MAX_ATTEMPTS, "effective_mode": mode},
    )
    Outbox.objects.create(
        message_id=message_id,
        topic="system.commands",
        message_key=str(job.id),
        payload={
            "message_id": str(message_id),
            "message_type": "RunSystemDiagnostic",
            "message_kind": "COMMAND",
            "schema_version": 1,
            "correlation_id": str(job.correlation_id),
            "causation_id": None,
            "timestamp": timezone.now().isoformat(),
            "source": "system",
            "payload": {
                "job_id": str(job.id),
                "generation": job.generation,
                "attempt_in_generation": 1,
                "mode": mode,
            },
        },
        headers=outbox_headers(str(job.correlation_id)),
    )
    return AcceptedJob(job, replay=False)


@transaction.atomic
def retry_diagnostic(*, job_id: uuid.UUID, idempotency_key: uuid.UUID) -> AcceptedJob:
    existing_request = RetryRequest.objects.select_for_update().filter(pk=idempotency_key).first()
    if existing_request is not None:
        if existing_request.job_id != job_id:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(
            Job.objects.get(pk=existing_request.job_id),
            replay=True,
            response=existing_request.response,
        )

    job = Job.objects.select_for_update().filter(pk=job_id).first()
    if job is None:
        raise LookupError("job-not-found")
    if job.status not in (Job.Status.FAILED, Job.Status.INTERRUPTED):
        raise ValueError("job-not-retryable")

    message_id = uuid.uuid4()
    job.generation += 1
    job.status = Job.Status.PENDING
    job.progress = 0
    job.result = None
    job.current_step = None
    job.error_code = None
    job.error_message = None
    job.started_at = None
    job.finished_at = None
    job.heartbeat_at = None
    job.lease_until = None
    job.worker_id = None
    job.active_execution_id = None
    job.active_message_id = message_id
    job.config_snapshot = {
        **job.config_snapshot,
        "effective_mode": "SUCCESS",
        "retry_generation": job.generation,
    }
    job.save()
    Outbox.objects.create(
        message_id=message_id,
        topic="system.commands",
        message_key=str(job.id),
        payload={
            "message_id": str(message_id),
            "message_type": "RunSystemDiagnostic",
            "message_kind": "COMMAND",
            "schema_version": 1,
            "correlation_id": str(job.correlation_id),
            "causation_id": None,
            "timestamp": timezone.now().isoformat(),
            "source": "system",
            "payload": {
                "job_id": str(job.id),
                "generation": job.generation,
                "attempt_in_generation": 1,
                "mode": "SUCCESS",
            },
        },
        headers=outbox_headers(str(job.correlation_id)),
    )
    response = {
        "job_id": str(job.id),
        "generation": job.generation,
        "status": job.status,
        "status_url": f"/api/v1/system/jobs/{job.id}",
    }
    RetryRequest.objects.create(
        key=idempotency_key, job=job, generation=job.generation, response=response
    )
    return AcceptedJob(job, replay=False)
