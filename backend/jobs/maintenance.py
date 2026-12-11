"""Transactional maintenance primitives for leases and technical retention."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from django.db import transaction
from django.db.models import Exists, OuterRef
from django.utils import timezone

from .consumer_identity import CONSUMER_NAME
from .models import Inbox, Job, JobAttempt, JobStep, Outbox
from market_data.import_job import resolve_failed_import_run


JOB_RETENTION_DAYS = 30


def reap_expired_leases(*, now: Any | None = None) -> int:
    """Fence expired work and leave it for explicit manual recovery."""
    current = now or timezone.now()
    count = 0
    with transaction.atomic():
        jobs = list(
            Job.objects.select_for_update().filter(
                status=Job.Status.RUNNING, lease_until__isnull=False, lease_until__lte=current
            )
        )
        for job in jobs:
            if job.active_execution_id is None:
                continue
            execution = JobAttempt.objects.filter(pk=job.active_execution_id).first()
            if execution is None:
                continue
            JobAttempt.objects.filter(pk=execution.pk).update(
                status=JobAttempt.Status.INTERRUPTED,
                finished_at=current,
                heartbeat_at=current,
                error_code="LEASE_EXPIRED",
                error_message="Worker lease expired",
                duration_ms=max(int((current - execution.started_at).total_seconds() * 1000), 0),
            )
            JobStep.objects.filter(execution_id=execution.pk, status=JobStep.Status.RUNNING).update(
                status=JobStep.Status.INTERRUPTED,
                finished_at=current,
                heartbeat_at=current,
                error_code="LEASE_EXPIRED",
                error_message="Worker lease expired",
            )
            is_market = job.job_type == "MARKET_IMPORT"
            if is_market:
                resolve_failed_import_run(job.id, now=current, error_code="LEASE_EXPIRED")
            job.status = Job.Status.INTERRUPTED
            job.finished_at = current
            job.heartbeat_at = None
            job.lease_until = None
            job.active_execution_id = None
            job.error_code = "LEASE_EXPIRED"
            job.error_message = "Worker lease expired"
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
            Inbox.objects.get_or_create(
                message_id=job.active_message_id,
                consumer_name=CONSUMER_NAME,
                defaults={"outcome": Inbox.Outcome.IGNORED},
            )
            event_id = __import__("uuid").uuid4()
            Outbox.objects.create(
                message_id=event_id,
                topic="system.events",
                message_key=str(job.id),
                payload={
                    "message_id": str(event_id),
                    "message_type": {
                        "MARKET_IMPORT": "MarketImportInterrupted",
                        "SOURCE_TEST": "SourceTestInterrupted",
                    }.get(job.job_type, "SystemDiagnosticInterrupted"),
                    "message_kind": "EVENT",
                    "schema_version": 1,
                    "correlation_id": str(job.correlation_id),
                    "causation_id": str(job.active_message_id),
                    "timestamp": current.isoformat(),
                    "source": "maintenance",
                    "payload": {
                        "job_id": str(job.id),
                        "generation": job.generation,
                        "execution_id": str(execution.id),
                        "error_code": "LEASE_EXPIRED",
                    },
                },
            )
            count += 1
    return count


def cleanup_terminal_jobs(*, now: Any | None = None, batch_size: int = 100) -> int:
    """Delete old terminal jobs only after publication and without analysis links."""
    from analysis.models import AIAnalysisRun
    from llm.models import Usage

    retained_run = Exists(AIAnalysisRun.objects.filter(job_id=OuterRef("pk")))
    retained_usage = Exists(Usage.objects.filter(job_id=OuterRef("pk")))
    disposable = Job.objects.filter(
        ~retained_run, ~retained_usage, technical_analysis_run__isnull=True
    )
    current = now or timezone.now()
    cutoff = current - timedelta(days=JOB_RETENTION_DAYS)
    deleted = 0
    candidates = disposable.filter(
        # INTERRUPTED jobs remain explicitly recoverable through manual retry
        # and must retain their history and idempotency records.
        status__in=(Job.Status.COMPLETED, Job.Status.FAILED),
        finished_at__isnull=False,
        finished_at__lt=cutoff,
    ).order_by("finished_at")[:batch_size]
    for job in candidates:
        if Outbox.objects.filter(message_key=str(job.pk), published_at__isnull=True).exists():
            continue
        with transaction.atomic():
            locked = Job.objects.select_for_update().filter(pk=job.pk).first()
            if (
                locked is None
                or locked.status not in (Job.Status.COMPLETED, Job.Status.FAILED)
                or locked.finished_at is None
                or locked.finished_at >= cutoff
                or Outbox.objects.filter(
                    message_key=str(job.pk), published_at__isnull=True
                ).exists()
                or not disposable.filter(pk=locked.pk).exists()
            ):
                continue
            locked.delete()
            deleted += 1
    return deleted
