from __future__ import annotations

import uuid
from typing import Any

from django.core.exceptions import ValidationError
from django.db import models


class ImmutableQuerySet(models.QuerySet[Any, Any]):
    """Prevent updates and deletes that would bypass model-level append-only guards."""

    def update(self, **kwargs: Any) -> int:
        raise ValidationError("persisted analysis records are immutable")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise ValidationError("persisted analysis records are immutable")


ImmutableManager = models.Manager.from_queryset(ImmutableQuerySet)


class AnalysisSnapshot(models.Model):
    """Append-only identity and exact inputs for one technical-analysis run."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instrument = models.ForeignKey(
        "market_data.Instrument", on_delete=models.PROTECT, related_name="analysis_snapshots"
    )
    interval = models.CharField(max_length=16)
    instrument_timezone = models.CharField(max_length=64)
    requested_from = models.DateTimeField()
    requested_to = models.DateTimeField()
    start_time = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)
    candles = models.JSONField()
    provenance = models.JSONField(default=dict)
    selected_indicators = models.JSONField(default=dict)
    algorithm_versions = models.JSONField(default=dict)
    config_version = models.CharField(max_length=64)
    schema_version = models.CharField(max_length=32, default="1")
    content_hash = models.CharField(max_length=64)
    content_hash_algorithm = models.CharField(max_length=16, default="sha256")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "analysis_snapshot"
        indexes = [
            models.Index(fields=("instrument", "-created_at"), name="analysis_snap_recent"),
            models.Index(fields=("content_hash",), name="analysis_snap_hash"),
        ]

    objects = ImmutableManager()

    def save(self, *args: Any, **kwargs: Any) -> None:
        using = kwargs.get("using") or self._state.db
        if self.pk and type(self).objects.using(using).filter(pk=self.pk).exists():
            raise ValidationError("analysis snapshots are immutable")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("analysis snapshots are immutable")


class AnalysisRun(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        RUNNING = "RUNNING", "Running"
        COMPLETED = "COMPLETED", "Completed"
        INSUFFICIENT_DATA = "INSUFFICIENT_DATA", "Insufficient data"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instrument = models.ForeignKey(
        "market_data.Instrument", on_delete=models.PROTECT, related_name="analysis_runs"
    )
    input_snapshot = models.ForeignKey(
        AnalysisSnapshot, on_delete=models.PROTECT, related_name="runs"
    )
    job = models.OneToOneField(
        "jobs.Job",
        on_delete=models.PROTECT,
        related_name="technical_analysis_run",
        null=True,
        blank=True,
    )
    effective_config = models.JSONField(default=dict)
    result_schema_version = models.CharField(max_length=32, default="1")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "analysis_run"
        indexes = [
            models.Index(fields=("instrument", "-created_at"), name="analysis_run_recent"),
            models.Index(fields=("status", "-created_at"), name="analysis_run_status"),
        ]


class TechnicalAnalysisResult(models.Model):
    """Immutable indicator output, deduplicated by run and logical effect key."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    analysis_run = models.ForeignKey(
        AnalysisRun, on_delete=models.PROTECT, related_name="technical_results"
    )
    snapshot = models.ForeignKey(
        AnalysisSnapshot, on_delete=models.PROTECT, related_name="technical_results"
    )
    indicator_key = models.CharField(max_length=64)
    algorithm_version = models.CharField(max_length=64)
    parameters = models.JSONField(default=dict)
    status = models.CharField(max_length=32)
    unit = models.CharField(max_length=32)
    values = models.JSONField(default=list)
    evidence_refs = models.JSONField(default=list)
    effect_key = models.CharField(max_length=255)
    effect_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "technical_analysis_result"
        constraints = [
            models.UniqueConstraint(
                fields=("analysis_run", "effect_key"), name="technical_result_effect"
            ),
        ]
        indexes = [
            models.Index(fields=("analysis_run", "indicator_key"), name="technical_result_lookup"),
            models.Index(fields=("snapshot",), name="technical_result_snapshot"),
        ]

    objects = ImmutableManager()

    def save(self, *args: Any, **kwargs: Any) -> None:
        using = kwargs.get("using") or self._state.db
        if self.pk and type(self).objects.using(using).filter(pk=self.pk).exists():
            raise ValidationError("technical analysis results are immutable")
        super().save(*args, **kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("technical analysis results are immutable")
