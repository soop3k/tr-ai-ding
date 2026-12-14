"""Bounded read-only job graph, step attempts, and execution statistics."""

from __future__ import annotations

from datetime import timedelta, timezone
from decimal import Decimal
import re
from typing import Any
from uuid import UUID

from django.core.paginator import Paginator
from django.db.models import (
    Avg,
    Count,
    DurationField,
    Exists,
    ExpressionWrapper,
    F,
    OuterRef,
    Q,
    Sum,
)
from django.db.models.functions import TruncDay, TruncHour
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from llm.models import Usage
from technical_analysis.application import TECHNICAL_CALCULATION_STEP, TECHNICAL_INPUT_STEP

from .application import ACTIVE_JOB_STATES
from .models import Job, JobAttempt, JobStep
from .presentation import (
    ContractAPIView,
    JobHistoryDateTimeField,
    JOB_TYPES,
    MONITORED_AGENTS,
    MONITORED_MODEL_PATTERN,
    _iso,
    _page_payload,
    problem,
)

_BASIC_STEPS = {
    "SYSTEM_DIAGNOSTIC": "diagnostic_checksum",
    "MARKET_IMPORT": "market_import",
    "SOURCE_TEST": "source_test",
}
_SAFE_CODE = re.compile(r"[A-Z][A-Z0-9_]{0,63}")
_TRACE_ID = re.compile(r"[a-f0-9]{32}")
_RESULT_IDS = (
    "snapshot_id",
    "technical_effect_id",
    "agent_effect_id",
    "invocation_id",
    "import_id",
)


def _status_problem(kind: str) -> Response:
    if kind == "validation-error":
        return problem(
            kind=kind,
            title="Invalid monitoring query",
            detail="Use supported, non-repeated query parameters and bounded ranges.",
            http_status=400,
        )
    return problem(kind=kind, title="Not found", detail="Unknown job or step.", http_status=404)


def _graph(job: Job) -> dict[str, tuple[str, tuple[str, ...]]]:
    if job.job_type == "TECHNICAL_ANALYSIS":
        if (
            job.status in ACTIVE_JOB_STATES
            or JobStep.objects.filter(job=job, step_id=TECHNICAL_INPUT_STEP).exists()
        ):
            return {
                TECHNICAL_INPUT_STEP: ("PYTHON", ()),
                TECHNICAL_CALCULATION_STEP: ("PYTHON", (TECHNICAL_INPUT_STEP,)),
            }
        return {TECHNICAL_CALCULATION_STEP: ("PYTHON", ())}

    if step := _BASIC_STEPS.get(job.job_type):
        return {step: ("PYTHON", ())}

    graph: dict[str, tuple[str, tuple[str, ...]]] = {"analysis_capture": ("PYTHON", ())}
    if job.job_type == "FULL_ANALYSIS":
        graph["analysis_technical_calculation"] = ("PYTHON", ("analysis_capture",))
    config = job.config_snapshot.get("analysis", {})
    selected = config.get("selected_roles", []) if isinstance(config, dict) else []
    roles = tuple(
        role for role in MONITORED_AGENTS if isinstance(selected, list) and role in selected
    )
    for role in roles:
        if role == "synthesis":
            if {"technical", "fundamental"}.issubset(roles):
                graph["analysis_synthesis"] = ("AI", ("analysis_technical", "analysis_fundamental"))
            continue
        predecessor = (
            "analysis_technical_calculation"
            if job.job_type == "FULL_ANALYSIS"
            else "analysis_capture"
        )
        graph[f"analysis_{role}"] = ("AI", (predecessor,))
    return graph


def _step_attempt(step: JobStep) -> dict[str, object]:
    result = step.result if isinstance(step.result, dict) else {}
    refs = {}
    for key in _RESULT_IDS:
        if isinstance(value := result.get(key), str):
            try:
                refs[key] = str(UUID(value))
            except ValueError:
                continue
    return {
        "id": str(step.pk),
        "execution_id": str(step.execution_id),
        "generation": step.execution.generation,
        "attempt_number": step.attempt_number,
        "status": step.status,
        "started_at": _iso(step.started_at),
        "finished_at": _iso(step.finished_at),
        "duration_ms": (
            max(0, int((step.finished_at - step.started_at).total_seconds() * 1000))
            if step.finished_at
            else None
        ),
        "trace_id": step.trace_id if _TRACE_ID.fullmatch(step.trace_id or "") else None,
        "error_code": step.error_code if _SAFE_CODE.fullmatch(step.error_code or "") else None,
        "references": refs,
    }


def _usd(value: Decimal | None) -> str | None:
    return format(value, ".12f") if value is not None else None


class JobStepsView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, job_id: UUID) -> Response:
        if request.query_params:
            return _status_problem("validation-error")
        job = Job.objects.filter(pk=job_id).first()
        if job is None:
            return _status_problem("job-not-found")

        nodes = []
        for key, (kind, dependencies) in _graph(job).items():
            attempt = (
                JobStep.objects.filter(job=job, step_id=key)
                .select_related("execution")
                .order_by("-attempt_number", "-started_at", "-id")
                .first()
            )
            usage = None
            if kind == "AI":
                usages = Usage.objects.filter(job_id=job_id, step_key=key)
                usage = _usage_totals(usages.aggregate(**_usage_aggregates()))
            nodes.append(
                {
                    "step_id": key,
                    "step_type": kind,
                    "dependencies": list(dependencies),
                    "status": attempt.status if attempt else "PLANNED",
                    "latest_attempt": _step_attempt(attempt) if attempt else None,
                    "executions_url": f"/api/v1/system/jobs/{job_id}/steps/{key}/executions",
                    "usage": usage,
                }
            )
        return Response(
            {"job_id": str(job_id), "steps": nodes}, headers={"Cache-Control": "no-store"}
        )


class StepAttemptQuery(serializers.Serializer[dict[str, Any]]):
    page = serializers.IntegerField(min_value=1, max_value=1000, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)


class StepExecutionsView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, job_id: UUID, step_key: str) -> Response:
        query = StepAttemptQuery(data=request.query_params.dict())
        if not query.is_valid() or any(
            key not in {"page", "page_size"} or len(values) != 1
            for key, values in request.query_params.lists()
        ):
            return _status_problem("validation-error")
        job = Job.objects.filter(pk=job_id).first()
        if job is None:
            return _status_problem("job-not-found")
        if step_key not in _graph(job):
            return _status_problem("step-not-found")
        data = query.validated_data
        paginator = Paginator(
            JobStep.objects.filter(job=job, step_id=step_key)
            .select_related("execution")
            .order_by("-attempt_number", "-started_at", "-id"),
            data["page_size"],
        )
        current = paginator.get_page(data["page"])
        return Response(
            _page_payload(
                request,
                current,
                paginator,
                [_step_attempt(step) for step in current],
                max_page=1000,
            ),
            headers={"Cache-Control": "no-store"},
        )


class StatisticsQuery(serializers.Serializer[dict[str, Any]]):
    from_date = JobHistoryDateTimeField(source="from")
    to = JobHistoryDateTimeField()
    granularity = serializers.ChoiceField(choices=("hour", "day"), default="day")
    type = serializers.ChoiceField(choices=JOB_TYPES, required=False)
    agent = serializers.ChoiceField(choices=MONITORED_AGENTS, required=False)
    model = serializers.RegexField(MONITORED_MODEL_PATTERN, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        days = 7 if attrs["granularity"] == "hour" else 90
        if not timedelta(0) < attrs["to"] - attrs["from"] <= timedelta(days=days):
            raise serializers.ValidationError(
                "The period is empty or too long for its granularity."
            )
        return attrs


def _usage_aggregates() -> dict[str, Any]:
    return {
        "calls": Count("pk"),
        "unknown_count": Count("pk", filter=Q(status=Usage.State.UNKNOWN)),
        "reserved_count": Count("pk", filter=Q(status=Usage.State.RESERVED)),
        "known_cost_usd": Sum("settled_usd"),
        "unknown_hold_usd": Sum("reserved_usd", filter=Q(status=Usage.State.UNKNOWN)),
        "reserved_usd": Sum("reserved_usd", filter=Q(status=Usage.State.RESERVED)),
        "prompt_tokens": Sum("prompt_tokens"),
        "completion_tokens": Sum("completion_tokens"),
    }


def _usage_totals(row: dict[str, Any]) -> dict[str, object]:
    return {
        **row,
        **{key: _usd(row[key]) for key in ("known_cost_usd", "unknown_hold_usd", "reserved_usd")},
    }


class JobStatisticsView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        params = request.query_params
        raw = params.dict()
        if any(
            key not in {"from", "to", "granularity", "type", "agent", "model"} or len(values) != 1
            for key, values in params.lists()
        ):
            return _status_problem("validation-error")
        if "from" in raw:
            raw["from_date"] = raw.pop("from")
        serializer = StatisticsQuery(data=raw)
        if not serializer.is_valid():
            return _status_problem("validation-error")

        filters = serializer.validated_data
        start, end = filters["from"], filters["to"]
        jobs = Job.objects.all()
        matching_usage = Usage.objects.all()
        if "type" in filters:
            jobs = jobs.filter(job_type=filters["type"])
            matching_usage = matching_usage.filter(job_id__in=jobs.values("pk"))
        if "agent" in filters:
            matching_usage = matching_usage.filter(step_key=f"analysis_{filters['agent']}")
        if "model" in filters:
            matching_usage = matching_usage.filter(
                Q(model=filters["model"]) | Q(actual_model=filters["model"])
            )
        usage = matching_usage.filter(created_at__gte=start, created_at__lt=end)
        period_jobs = jobs
        if "agent" in filters or "model" in filters:
            period_jobs = period_jobs.filter(Exists(matching_usage.filter(job_id=OuterRef("pk"))))

        terminal_states = (
            Job.Status.COMPLETED,
            Job.Status.FAILED,
            Job.Status.INTERRUPTED,
            Job.Status.CANCELLED,
        )
        terminal_jobs = period_jobs.filter(
            status__in=terminal_states, finished_at__gte=start, finished_at__lt=end
        )
        queued_jobs = period_jobs.exclude(status__in=terminal_states).filter(
            created_at__gte=start, created_at__lt=end
        )
        statuses = dict(
            (terminal_jobs | queued_jobs)
            .values_list("status")
            .annotate(total=Count("pk"))
            .order_by()
        )
        attempts = JobAttempt.objects.filter(
            job_id__in=period_jobs.values("pk"), started_at__gte=start, started_at__lt=end
        )
        timing = terminal_jobs.exclude(started_at__isnull=True)
        duration = timing.aggregate(
            value=Avg(
                ExpressionWrapper(F("finished_at") - F("started_at"), output_field=DurationField())
            )
        )["value"]
        trunc = TruncHour if filters["granularity"] == "hour" else TruncDay
        timeline = usage.annotate(bucket=trunc("created_at", tzinfo=timezone.utc)).values("bucket")
        chart = [
            {"bucket": _iso(row.pop("bucket")), **_usage_totals(row)}
            for row in timeline.annotate(**_usage_aggregates()).order_by("bucket")
        ]
        # Model cardinality is bounded in the response even when operator routes
        # have changed many times over the selected period.
        grouped = list(
            usage.values("step_key", "model", "actual_model")
            .annotate(**_usage_aggregates())
            .order_by("-calls", "step_key", "model", "actual_model")[:101]
        )
        active_jobs = jobs.filter(status=Job.Status.RUNNING)
        active_steps = JobStep.objects.filter(
            job_id__in=active_jobs.values("pk"),
            status=JobStep.Status.RUNNING,
            execution_id=F("job__active_execution_id"),
        )
        if "agent" in filters:
            active_steps = active_steps.filter(step_id=f"analysis_{filters['agent']}")
        if "model" in filters:
            active_usage = Usage.objects.filter(
                job_id=OuterRef("job_id"),
                step_key=OuterRef("step_id"),
                generation=OuterRef("execution__generation"),
                attempt=OuterRef("attempt_number"),
                status=Usage.State.RESERVED,
            ).filter(Q(model=filters["model"]) | Q(actual_model=filters["model"]))
            active_steps = active_steps.filter(Exists(active_usage))
        if "agent" in filters or "model" in filters:
            active_jobs = active_jobs.filter(pk__in=active_steps.values("job_id"))
        active_agents = dict(
            active_steps.filter(step_id__in=[f"analysis_{role}" for role in MONITORED_AGENTS])
            .values_list("step_id")
            .annotate(total=Count("pk"))
            .order_by()
        )
        execution_buckets = (
            terminal_jobs.annotate(bucket=trunc("finished_at", tzinfo=timezone.utc))
            .values("bucket")
            .annotate(
                completed=Count("pk", filter=Q(status=Job.Status.COMPLETED)),
                failed=Count("pk", filter=Q(status=Job.Status.FAILED)),
                cancelled=Count("pk", filter=Q(status=Job.Status.CANCELLED)),
                avg_duration=Avg(
                    ExpressionWrapper(
                        F("finished_at") - F("started_at"), output_field=DurationField()
                    )
                ),
            )
            .order_by("bucket")
        )
        retry_buckets = dict(
            attempts.filter(
                trigger__in=(JobAttempt.Trigger.MANUAL_RETRY, JobAttempt.Trigger.AUTO_RETRY)
            )
            .annotate(bucket=trunc("started_at", tzinfo=timezone.utc))
            .values_list("bucket")
            .annotate(total=Count("pk"))
            .order_by()
        )
        execution_timeline = []
        for row in execution_buckets:
            bucket = row.pop("bucket")
            bucket_duration = row.pop("avg_duration")
            execution_timeline.append(
                {
                    **row,
                    "bucket": _iso(bucket),
                    "retry_count": retry_buckets.pop(bucket, 0),
                    "average_duration_ms": max(0, int(bucket_duration.total_seconds() * 1000))
                    if bucket_duration is not None
                    else None,
                }
            )
        for bucket, retry_count in retry_buckets.items():
            execution_timeline.append(
                {
                    "bucket": _iso(bucket),
                    "completed": 0,
                    "failed": 0,
                    "cancelled": 0,
                    "retry_count": retry_count,
                    "average_duration_ms": None,
                }
            )
        return Response(
            {
                "from": _iso(start),
                "to": _iso(end),
                "granularity": filters["granularity"],
                "status_counts": {value: statuses.get(value, 0) for value in Job.Status.values},
                "retry_count": attempts.filter(
                    trigger__in=(JobAttempt.Trigger.MANUAL_RETRY, JobAttempt.Trigger.AUTO_RETRY)
                ).count(),
                "active_count": active_jobs.count(),
                "active_agents": {
                    role: active_agents.get(f"analysis_{role}", 0) for role in MONITORED_AGENTS
                },
                "execution_timeline": sorted(
                    execution_timeline, key=lambda row: row["bucket"] or ""
                ),
                "average_duration_ms": max(0, int(duration.total_seconds() * 1000))
                if duration is not None
                else None,
                "currency": "USD",
                "usage": _usage_totals(usage.aggregate(**_usage_aggregates())),
                "usage_by_agent_model": [_usage_totals(row) for row in grouped[:100]],
                "usage_groups_truncated": len(grouped) > 100,
                "usage_timeline": chart,
            },
            headers={"Cache-Control": "no-store"},
        )
