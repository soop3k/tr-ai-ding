from __future__ import annotations

import uuid

from django.db import models


class Job(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING"
        RUNNING = "RUNNING"
        RETRYING = "RETRYING"
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"
        INTERRUPTED = "INTERRUPTED"
        CANCELLED = "CANCELLED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job_type = models.CharField(max_length=64, default="SYSTEM_DIAGNOSTIC")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    payload = models.JSONField(default=dict)
    result = models.JSONField(null=True, blank=True)
    progress = models.PositiveSmallIntegerField(default=0)
    current_step = models.CharField(max_length=64, null=True, blank=True)
    correlation_id = models.UUIDField(default=uuid.uuid4)
    active_message_id = models.UUIDField()
    generation = models.PositiveIntegerField(default=1)
    attempt_count = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    worker_id = models.CharField(max_length=128, null=True, blank=True)
    active_execution_id = models.UUIDField(null=True, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    error_message = models.CharField(max_length=512, null=True, blank=True)
    request_idempotency_key = models.UUIDField(unique=True)
    request_hash = models.CharField(max_length=64)
    config_snapshot = models.JSONField(default=dict)

    class Meta:
        db_table = "jobs_job"
        indexes = [
            models.Index(fields=("status", "lease_until")),
            models.Index(fields=("-created_at", "id")),
            models.Index(fields=("status", "finished_at")),
            models.Index(fields=("correlation_id",)),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=("request_hash",),
                condition=models.Q(
                    job_type="MARKET_IMPORT", status__in=("PENDING", "RUNNING", "RETRYING")
                ),
                name="jobs_active_market_import_intent",
            ),
            models.CheckConstraint(
                condition=models.Q(progress__gte=0) & models.Q(progress__lte=100),
                name="jobs_job_progress_0_100",
            ),
        ]


class JobAttempt(models.Model):
    class Trigger(models.TextChoices):
        INITIAL = "INITIAL"
        AUTO_RETRY = "AUTO_RETRY"
        MANUAL_RETRY = "MANUAL_RETRY"

    class Status(models.TextChoices):
        RUNNING = "RUNNING"
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"
        INTERRUPTED = "INTERRUPTED"
        CANCELLED = "CANCELLED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="attempts")
    generation = models.PositiveIntegerField()
    attempt_number = models.PositiveIntegerField()
    attempt_in_generation = models.PositiveIntegerField()
    message_id = models.UUIDField()
    trigger = models.CharField(max_length=16, choices=Trigger.choices)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RUNNING)
    worker_id = models.CharField(max_length=128)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    trace_id = models.CharField(max_length=32, null=True, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    error_message = models.CharField(max_length=512, null=True, blank=True)
    duration_ms = models.PositiveBigIntegerField(null=True, blank=True)

    class Meta:
        db_table = "jobs_execution"
        constraints = [
            models.UniqueConstraint(
                fields=("job", "attempt_number"), name="jobs_execution_job_attempt"
            ),
            models.UniqueConstraint(
                fields=("job", "generation", "attempt_in_generation"),
                name="jobs_execution_job_generation_attempt",
            ),
        ]


class JobStep(models.Model):
    """Durable monitoring record for one Flow step in one execution."""

    class Status(models.TextChoices):
        RUNNING = "RUNNING"
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"
        INTERRUPTED = "INTERRUPTED"
        CANCELLED = "CANCELLED"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    execution = models.ForeignKey(JobAttempt, on_delete=models.CASCADE, related_name="steps")
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="steps")
    step_id = models.CharField(max_length=64)
    step_type = models.CharField(max_length=16, default="PYTHON")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.RUNNING)
    attempt_number = models.PositiveIntegerField()
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    heartbeat_at = models.DateTimeField(null=True, blank=True)
    error_code = models.CharField(max_length=64, null=True, blank=True)
    error_message = models.CharField(max_length=512, null=True, blank=True)
    result = models.JSONField(null=True, blank=True)
    trace_id = models.CharField(max_length=32, null=True, blank=True)

    class Meta:
        db_table = "jobs_step"
        constraints = [
            models.UniqueConstraint(
                fields=("execution", "step_id"), name="jobs_step_execution_step"
            )
        ]


# Domain vocabulary used by integrations that call an execution a step run.
StepExecution = JobStep


class Outbox(models.Model):
    message_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    topic = models.CharField(max_length=128)
    message_key = models.CharField(max_length=128)
    payload = models.JSONField(default=dict)
    headers = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    published_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.CharField(max_length=512, null=True, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "messaging_outbox"
        indexes = [models.Index(fields=("published_at", "created_at"))]


class ProcessHeartbeat(models.Model):
    class Role(models.TextChoices):
        WORKER = "worker"
        MARKET_WORKER = "market-worker"
        ANALYSIS_WORKER = "analysis-worker"
        OUTBOX_PUBLISHER = "outbox"

    role = models.CharField(max_length=32, primary_key=True, choices=Role.choices)
    instance_id = models.CharField(max_length=128)
    started_at = models.DateTimeField()
    heartbeat_at = models.DateTimeField()

    class Meta:
        db_table = "jobs_process_heartbeat"


class Inbox(models.Model):
    class Outcome(models.TextChoices):
        COMPLETED = "COMPLETED"
        FAILED = "FAILED"
        IGNORED = "IGNORED"
        RETRIED = "RETRIED"

    id = models.BigAutoField(primary_key=True)
    message_id = models.UUIDField()
    consumer_name = models.CharField(max_length=128)
    processed_at = models.DateTimeField(auto_now_add=True)
    outcome = models.CharField(max_length=16, choices=Outcome.choices)

    class Meta:
        db_table = "messaging_inbox"
        constraints = [
            models.UniqueConstraint(
                fields=("message_id", "consumer_name"), name="messaging_inbox_message_consumer"
            )
        ]
        indexes = [models.Index(fields=("processed_at",))]


class RetryRequest(models.Model):
    key = models.UUIDField(primary_key=True)
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name="retry_requests")
    generation = models.PositiveIntegerField()
    response = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "jobs_retry_request"


class MarketImportRequestKey(models.Model):
    """Additional HTTP idempotency keys bound to an existing active import."""

    key = models.UUIDField(primary_key=True)
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
