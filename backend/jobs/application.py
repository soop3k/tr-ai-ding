from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db import connection, transaction
from django.utils import timezone

from .models import Job, MarketImportRequestKey, Outbox, RetryRequest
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
    "MARKET_IMPORT": JobTypePolicy("MARKET_IMPORT", timeout_seconds=300),
    "SOURCE_TEST": JobTypePolicy("SOURCE_TEST", max_attempts=1),
    "TECHNICAL_ANALYSIS": JobTypePolicy(
        "TECHNICAL_ANALYSIS", timeout_seconds=120, lease_seconds=140
    ),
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
def accept_technical_analysis(
    *, payload: dict[str, object], idempotency_key: uuid.UUID
) -> AcceptedJob:
    """Accept a validated technical-analysis command into the existing durable registry."""
    _lock_create_key(idempotency_key)
    identity_payload = dict(payload)
    requested_history_days = identity_payload.get("history_days")
    if "history_days" in identity_payload:
        identity_payload.pop("from", None)
        identity_payload.pop("to", None)
        identity_payload["history_days"] = requested_history_days
    digest = market_import_request_hash(identity_payload)
    existing = _job_for_create_key(idempotency_key)
    if existing is not None:
        if existing.job_type != "TECHNICAL_ANALYSIS" or existing.request_hash != digest:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(existing, replay=True)
    from market_data.models import Instrument

    # Serialize identical business intents even when callers use different keys.
    # PostgreSQL advisory locks cover the no-row-yet case within this transaction.
    _lock_create_key(uuid.uuid5(uuid.NAMESPACE_URL, f"urn:traiding:technical-run:{digest}"))
    active = Job.objects.filter(
        job_type="TECHNICAL_ANALYSIS", request_hash=digest, status__in=ACTIVE_JOB_STATES
    ).first()
    if active is not None:
        MarketImportRequestKey.objects.get_or_create(key=idempotency_key, defaults={"job": active})
        return AcceptedJob(active, replay=True)

    instrument_id = str(payload["instrument_id"])
    if not Instrument.objects.filter(pk=instrument_id).exists():
        raise LookupError("instrument-not-found")
    job = Job.objects.create(
        job_type="TECHNICAL_ANALYSIS",
        status=Job.Status.PENDING,
        payload=payload,
        correlation_id=uuid.uuid4(),
        active_message_id=uuid.uuid4(),
        request_idempotency_key=idempotency_key,
        request_hash=digest,
        config_snapshot={
            "max_attempts": policy_for("TECHNICAL_ANALYSIS").max_attempts,
            "technical_analysis": payload,
            "config_version": "1",
        },
    )
    enqueue_job_command(job, attempt=1)
    return AcceptedJob(job, replay=False)


ACTIVE_JOB_STATES = (Job.Status.PENDING, Job.Status.RUNNING, Job.Status.RETRYING)


def _lock_create_key(key: uuid.UUID) -> None:
    # Creation keys may be stored on either a Job or an alias of an active
    # import. Serialize access even when neither table has a row to lock yet.
    if connection.vendor == "postgresql":
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(%s)",
                [int.from_bytes(key.bytes[:8], byteorder="big", signed=True)],
            )


def _job_for_create_key(key: uuid.UUID) -> Job | None:
    job = Job.objects.filter(request_idempotency_key=key).first()
    if job is not None:
        return job
    binding = MarketImportRequestKey.objects.select_related("job").filter(pk=key).first()
    return binding.job if binding is not None else None


def enqueue_job_command(
    job: Job,
    *,
    attempt: int,
    causation_id: uuid.UUID | None = None,
    headers: dict[str, str] | None = None,
) -> None:
    message_type = {
        "MARKET_IMPORT": "ImportMarketData",
        "SOURCE_TEST": "TestMarketDataSource",
        "SYSTEM_DIAGNOSTIC": "RunSystemDiagnostic",
        "TECHNICAL_ANALYSIS": "RunTechnicalAnalysis",
    }[job.job_type]
    is_diagnostic = job.job_type == "SYSTEM_DIAGNOSTIC"
    command_input = (
        {"mode": job.config_snapshot.get("effective_mode", job.payload["mode"])}
        if is_diagnostic
        else {}
    )
    Outbox.objects.create(
        message_id=job.active_message_id,
        topic="system.commands",
        message_key=str(job.id),
        payload={
            "message_id": str(job.active_message_id),
            "message_type": message_type,
            "message_kind": "COMMAND",
            "schema_version": 1,
            "correlation_id": str(job.correlation_id),
            "causation_id": str(causation_id) if causation_id else None,
            "timestamp": timezone.now().isoformat(),
            "source": "system"
            if is_diagnostic
            else ("analysis" if job.job_type == "TECHNICAL_ANALYSIS" else "market-data"),
            "payload": {
                "job_id": str(job.id),
                "generation": job.generation,
                "attempt_in_generation": attempt,
                **command_input,
            },
        },
        headers=headers if headers is not None else outbox_headers(str(job.correlation_id)),
    )


@transaction.atomic
def accept_market_import(*, payload: dict[str, object], idempotency_key: uuid.UUID) -> AcceptedJob:
    """Accept a validated import command without performing provider I/O."""
    from market_data.import_job import verified_alpaca_symbol
    from market_data.models import ImportRun, Instrument

    _lock_create_key(idempotency_key)
    digest = market_import_request_hash(payload)
    existing = _job_for_create_key(idempotency_key)
    if existing is not None:
        if existing.job_type != "MARKET_IMPORT" or existing.request_hash != digest:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(existing, replay=True)

    # Serialize identical submissions (including ones with different keys)
    # and manual retries before creating another active import.
    instrument = (
        Instrument.objects.select_for_update(no_key=True)
        .filter(pk=str(payload["instrument_id"]))
        .first()
    )
    if instrument is None:
        raise LookupError("instrument-not-found")
    active = Job.objects.filter(
        job_type="MARKET_IMPORT", request_hash=digest, status__in=ACTIVE_JOB_STATES
    ).first()
    if active is not None:
        MarketImportRequestKey.objects.create(key=idempotency_key, job=active)
        return AcceptedJob(active, replay=True)

    end = datetime.fromisoformat(str(payload["to"])) if "to" in payload else timezone.now()
    start = (
        datetime.fromisoformat(str(payload["from"]))
        if "from" in payload
        else end - timedelta(days=30)
    )
    provider_symbol = verified_alpaca_symbol(instrument.pk, instrument.exchange)
    snapshot = {
        **payload,
        "from": start.isoformat(),
        "to": end.isoformat(),
        "provider_symbol": provider_symbol,
    }
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        status=Job.Status.PENDING,
        payload=snapshot,
        correlation_id=uuid.uuid4(),
        active_message_id=uuid.uuid4(),
        request_idempotency_key=idempotency_key,
        request_hash=digest,
        config_snapshot={
            "max_attempts": policy_for("MARKET_IMPORT").max_attempts,
            "market_import": snapshot,
        },
    )
    ImportRun.objects.create(
        job=job,
        instrument=instrument,
        interval=str(payload["interval"]),
        provider="ALPACA",
        provider_symbol=provider_symbol,
        feed=str(payload["feed"]),
        adjustment=str(payload["adjustment"]),
        requested_from=start,
        requested_to=end,
        selected_route={
            "provider": "ALPACA",
            "feed": payload["feed"],
            "adjustment": payload["adjustment"],
        },
    )
    enqueue_job_command(job, attempt=1)
    return AcceptedJob(job, replay=False)


def _lock_source_test_intent(digest: str) -> None:
    _lock_create_key(uuid.uuid5(uuid.NAMESPACE_URL, f"urn:traiding:source-test:{digest}"))


@transaction.atomic
def accept_source_test(
    *, feed: str, configured: bool, idempotency_key: uuid.UUID, provider: str = "ALPACA"
) -> AcceptedJob:
    payload: dict[str, object] = {"provider": provider, "feed": feed}
    digest = market_import_request_hash(payload)
    _lock_create_key(idempotency_key)
    existing = _job_for_create_key(idempotency_key)
    if existing is not None:
        if existing.job_type != "SOURCE_TEST" or existing.request_hash != digest:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(existing, replay=True)
    if not configured:
        raise LookupError("provider-not-configured")

    _lock_source_test_intent(digest)
    active = Job.objects.filter(
        job_type="SOURCE_TEST", request_hash=digest, status__in=ACTIVE_JOB_STATES
    ).first()
    if active is not None:
        MarketImportRequestKey.objects.create(key=idempotency_key, job=active)
        return AcceptedJob(active, replay=True)
    job = Job.objects.create(
        job_type="SOURCE_TEST",
        status=Job.Status.PENDING,
        payload=payload,
        correlation_id=uuid.uuid4(),
        active_message_id=uuid.uuid4(),
        request_idempotency_key=idempotency_key,
        request_hash=digest,
        config_snapshot={"max_attempts": policy_for("SOURCE_TEST").max_attempts},
    )
    enqueue_job_command(job, attempt=1)
    return AcceptedJob(job, replay=False)


@transaction.atomic
def accept_diagnostic(*, mode: str, idempotency_key: uuid.UUID) -> AcceptedJob:
    digest = request_hash(mode)
    _lock_create_key(idempotency_key)
    existing = _job_for_create_key(idempotency_key)
    if existing is not None:
        if existing.job_type != "SYSTEM_DIAGNOSTIC" or existing.request_hash != digest:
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
    enqueue_job_command(job, attempt=1)
    return AcceptedJob(job, replay=False)


@transaction.atomic
def retry_job(*, job_id: uuid.UUID, idempotency_key: uuid.UUID) -> AcceptedJob:
    from market_data.models import ImportRun, Instrument

    _lock_create_key(idempotency_key)
    existing_request = RetryRequest.objects.select_for_update().filter(pk=idempotency_key).first()
    if existing_request is not None:
        if existing_request.job_id != job_id:
            raise ValueError("idempotency-conflict")
        return AcceptedJob(
            Job.objects.get(pk=existing_request.job_id),
            replay=True,
            response=existing_request.response,
        )

    market_run = ImportRun.objects.filter(job_id=job_id).first()
    if market_run is not None:
        Instrument.objects.select_for_update(no_key=True).get(pk=market_run.instrument_id)
    source_digest = (
        Job.objects.filter(pk=job_id, job_type="SOURCE_TEST")
        .values_list("request_hash", flat=True)
        .first()
    )
    if source_digest is not None:
        _lock_source_test_intent(source_digest)
    job = Job.objects.select_for_update().filter(pk=job_id).first()
    if job is None:
        raise LookupError("job-not-found")
    if job.status not in (Job.Status.FAILED, Job.Status.INTERRUPTED):
        raise ValueError("job-not-retryable")
    if (
        source_digest is not None
        and Job.objects.filter(
            job_type="SOURCE_TEST", request_hash=source_digest, status__in=ACTIVE_JOB_STATES
        ).exists()
    ):
        raise ValueError("job-not-retryable")

    if market_run is not None:
        if Job.objects.filter(
            job_type="MARKET_IMPORT", request_hash=job.request_hash, status__in=ACTIVE_JOB_STATES
        ).exists():
            raise ValueError("job-not-retryable")
        ImportRun.objects.filter(pk=market_run.pk).update(
            status=ImportRun.Status.PENDING, finished_at=None, started_at=None, issues=[]
        )

    prior_message_id = job.active_message_id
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
    job.active_message_id = uuid.uuid4()
    job.config_snapshot = {**job.config_snapshot, "retry_generation": job.generation}
    if job.job_type == "SYSTEM_DIAGNOSTIC":
        job.config_snapshot["effective_mode"] = "SUCCESS"
    job.save()
    enqueue_job_command(job, attempt=1, causation_id=prior_message_id)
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


# Preserve the existing application entry point used by diagnostic integrations.
retry_diagnostic = retry_job
