"""Append-only AI analysis evidence, accepted step effects and final reports."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.db import models


class _ImmutableQuerySet(models.QuerySet[Any, Any]):
    def bulk_create(self, *args: Any, **kwargs: Any) -> list[Any]:
        raise ValidationError("analysis evidence must be appended individually")

    def update(self, **kwargs: Any) -> int:
        raise ValidationError("analysis evidence is immutable")

    def delete(self) -> tuple[int, dict[str, int]]:
        raise ValidationError("analysis evidence is immutable")


class _ImmutableRecord(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = models.Manager.from_queryset(_ImmutableQuerySet)()

    class Meta:
        abstract = True

    def save(self, *args: Any, **kwargs: Any) -> None:
        # Even an instance reconstructed with an existing PK may only attempt an INSERT.
        if args or kwargs.get("force_update") or kwargs.get("update_fields") is not None:
            raise ValidationError("analysis evidence is immutable")
        kwargs["force_insert"] = True
        super().save(**kwargs)

    def delete(self, *args: Any, **kwargs: Any) -> tuple[int, dict[str, int]]:
        raise ValidationError("analysis evidence is immutable")


class InputSnapshot(_ImmutableRecord):
    instrument_id = models.UUIDField(db_index=True)
    evidence = models.JSONField()
    effective_config = models.JSONField()
    content_hash = models.CharField(max_length=64)

    class Meta:
        db_table = "analysis_ai_input_snapshot"


class AIAnalysisRun(_ImmutableRecord):
    # The Job Registry owns lifecycle/status; stable references avoid a second job model.
    job_id = models.UUIDField(unique=True)
    input_snapshot = models.OneToOneField(
        InputSnapshot, on_delete=models.PROTECT, related_name="analysis_run"
    )

    class Meta:
        db_table = "analysis_ai_run"


class TechnicalEffect(_ImmutableRecord):
    run = models.OneToOneField(
        AIAnalysisRun, on_delete=models.PROTECT, related_name="technical_effect"
    )
    indicators = models.JSONField()
    content_hash = models.CharField(max_length=64)

    class Meta:
        db_table = "analysis_ai_technical_effect"


class AgentEffect(_ImmutableRecord):
    run = models.ForeignKey(AIAnalysisRun, on_delete=models.PROTECT, related_name="agent_effects")
    role = models.CharField(max_length=16)
    effective_model = models.CharField(max_length=64)
    validated_report = models.JSONField()
    content_hash = models.CharField(max_length=64)

    class Meta:
        db_table = "analysis_agent_result"
        constraints = [
            models.UniqueConstraint(fields=("run", "role"), name="analysis_agent_role_effect"),
        ]


class ReportEffect(_ImmutableRecord):
    run = models.OneToOneField(
        AIAnalysisRun, on_delete=models.PROTECT, related_name="report_effect"
    )
    validated_report = models.JSONField()
    content_hash = models.CharField(max_length=64)

    class Meta:
        db_table = "analysis_ai_report_effect"
