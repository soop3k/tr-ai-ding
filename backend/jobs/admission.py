"""Transactional worker admission without changing the existing lease lifecycle."""

from __future__ import annotations

from datetime import datetime, timedelta

from django.conf import settings
from django.db import connection
from django.db.models import Exists, OuterRef, Q

from llm.models import Usage

from .models import Job

# Fixed namespace and lock ordering even when a full analysis uses two pools.
_LOCK_NAMESPACE = 20261211
_POOLS = (
    (1, "JOB_IMPORT_CONCURRENCY", ("MARKET_IMPORT", "SOURCE_TEST")),
    (2, "JOB_PYTHON_CONCURRENCY", ("TECHNICAL_ANALYSIS", "FULL_ANALYSIS")),
    (3, "JOB_LLM_CONCURRENCY", ("AI_ANALYSIS", "FULL_ANALYSIS")),
)


def has_job_capacity(job_type: str, now: datetime) -> bool:
    """Check all relevant limits inside the same transaction that claims the job."""
    if not settings.JOB_LANE_LIMITS_ENABLED:
        return True

    for pool, setting, job_types in _POOLS:
        if job_type not in job_types:
            continue
        # A contended pool needs another delivery, not a blocking claim or a new attempt.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_xact_lock(%s, %s)", [_LOCK_NAMESPACE, pool])
            locked = cursor.fetchone()
        if not locked or not locked[0]:
            return False
        live = Q(status=Job.Status.RUNNING, lease_until__gt=now)
        if setting == "JOB_LLM_CONCURRENCY":
            # Cancellation stops new work but does not stop an already-dispatched model call.
            # Keep its recent reservations in the pool beyond the configured transport timeout.
            in_flight = Usage.objects.filter(
                job_id=OuterRef("pk"),
                status=Usage.State.RESERVED,
                created_at__gt=now - timedelta(minutes=5),
            )
            active = Job.objects.filter(job_type__in=job_types).filter(live | Exists(in_flight))
        else:
            active = Job.objects.filter(live, job_type__in=job_types)
        if active.count() >= getattr(settings, setting):
            return False
    return True
