from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlencode, urlparse

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.db.models import Case, CharField, Exists, OuterRef, Q, When
from django.db.models.fields.json import KeyTextTransform
from django.middleware.csrf import get_token
from django.utils.dateparse import parse_datetime
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from opentelemetry.trace import get_current_span
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.request import Request
from rest_framework.views import APIView

from market_data.models import Instrument

from .application import (
    ACTIVE_JOB_STATES,
    AI_ANALYSIS_TYPES,
    accept_diagnostic,
    accept_market_import,
    retry_job,
)
from .models import Job, JobAttempt, JobStep

HISTORY_ANALYSIS_TYPES = AI_ANALYSIS_TYPES | {"TECHNICAL_ANALYSIS"}


class DiagnosticRequestSerializer(serializers.Serializer[dict[str, Any]]):
    mode = serializers.ChoiceField(choices=("SUCCESS", "FAILURE_ONCE", "FAILURE_ALWAYS"))


class MarketImportRequestSerializer(serializers.Serializer[dict[str, Any]]):
    instrument_id = serializers.UUIDField()
    provider_venue = serializers.RegexField(r"\A[A-Z0-9]{2,8}\Z", required=False)
    interval = serializers.ChoiceField(choices=("5m", "15m", "1h", "1D"))
    from_date = serializers.DateTimeField(required=False, source="from")
    to_date = serializers.DateTimeField(required=False, source="to")
    feed = serializers.ChoiceField(choices=("iex", "sip", "twelve_data"), default="iex")
    adjustment = serializers.ChoiceField(choices=("raw", "split", "dividend", "all"), default="raw")

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        from market_data.provider_port import MAX_RANGE

        start = attrs.get("from")
        end = attrs.get("to")
        if (start is None) != (end is None):
            raise serializers.ValidationError("from_date and to_date must be supplied together.")
        if start is not None and end is not None and (end <= start or end - start > MAX_RANGE):
            raise serializers.ValidationError("The range must be increasing and at most 366 days.")
        return attrs


@method_decorator(csrf_protect, name="dispatch")
class MarketImportJobCreateView(APIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request: Request) -> Response:
        raw_key = request.headers.get("Idempotency-Key")
        if not raw_key:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key is required.",
                http_status=400,
            )
        try:
            idempotency_key = uuid.UUID(raw_key)
        except (ValueError, AttributeError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key must be a UUID.",
                http_status=400,
            )
        serializer = MarketImportRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The import request is invalid.",
                http_status=400,
                errors=_validation_errors(serializer.errors),
            )
        payload = dict(serializer.validated_data)
        payload["instrument_id"] = str(payload["instrument_id"])
        for key in ("from", "to"):
            if key in payload:
                payload[key] = payload[key].isoformat()
        try:
            accepted = accept_market_import(payload=payload, idempotency_key=idempotency_key)
        except LookupError:
            return problem(
                kind="instrument-not-found",
                title="Instrument not found",
                detail="The requested instrument does not exist.",
                http_status=404,
            )
        except ValueError as exc:
            if str(exc) == "unsupported-capability":
                return problem(
                    kind="unsupported-capability",
                    title="Unsupported capability",
                    detail="The selected provider venue is not verified for this instrument.",
                    http_status=422,
                )
            if str(exc) == "idempotency-conflict":
                return problem(
                    kind="idempotency-conflict",
                    title="Idempotency conflict",
                    detail="The Idempotency-Key was already used with a different request.",
                    http_status=409,
                )
            raise
        job = accepted.job
        return Response(
            {
                "job_id": str(job.id),
                "generation": job.generation,
                "status": job.status,
                "status_url": f"/api/v1/system/jobs/{job.id}",
            },
            status=202,
            headers={"Location": f"/api/v1/system/jobs/{job.id}", "Cache-Control": "no-store"},
        )


class RetryRequestSerializer(serializers.Serializer[dict[str, Any]]):
    pass


def _trace_id() -> str | None:
    context = get_current_span().get_span_context()
    return f"{context.trace_id:032x}" if context.is_valid else None


def _problem_payload(
    *,
    kind: str,
    title: str,
    detail: str,
    http_status: int,
    errors: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "type": f"urn:traiding:error:{kind}",
        "title": title,
        "status": http_status,
        "detail": detail,
        "trace_id": _trace_id(),
    }
    if errors:
        payload["errors"] = errors
    return payload


def problem(
    *,
    kind: str,
    title: str,
    detail: str,
    http_status: int,
    errors: list[dict[str, str]] | None = None,
) -> Response:
    response = Response(
        _problem_payload(
            kind=kind,
            title=title,
            detail=detail,
            http_status=http_status,
            errors=errors,
        ),
        status=http_status,
        content_type="application/problem+json",
    )
    response["Cache-Control"] = "no-store"
    trace_id = response.data.get("trace_id")
    if trace_id:
        response["X-Trace-ID"] = trace_id
    return response


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    del request, reason
    trace_id = _trace_id()
    response = JsonResponse(
        _problem_payload(
            kind="csrf-failed",
            title="CSRF validation failed",
            detail="The request failed CSRF or same-origin validation.",
            http_status=status.HTTP_403_FORBIDDEN,
            errors=[
                {
                    "field": "csrf_token",
                    "code": "csrf_failed",
                    "message": "A valid same-origin CSRF token is required.",
                }
            ],
        ),
        status=status.HTTP_403_FORBIDDEN,
        content_type="application/problem+json",
    )
    response["Cache-Control"] = "no-store"
    if trace_id:
        response["X-Trace-ID"] = trace_id
    return response


def _validation_errors(errors: Any, field: str = "") -> list[dict[str, str]]:
    if isinstance(errors, dict):
        flattened: list[dict[str, str]] = []
        for nested_field, nested_errors in errors.items():
            flattened.extend(_validation_errors(nested_errors, str(nested_field)))
        return flattened
    if isinstance(errors, (list, tuple)):
        flattened = []
        for nested_error in errors:
            flattened.extend(_validation_errors(nested_error, field))
        return flattened
    code = str(getattr(errors, "code", "invalid") or "invalid")
    return [{"field": field or "request", "code": code, "message": str(errors)}]


class ContractAPIView(APIView):
    """APIView with the repository-wide Problem Details error shape."""

    def handle_exception(self, exc: Exception) -> Response:
        response = super().handle_exception(exc)
        if response is None:
            return problem(
                kind="internal-error",
                title="Internal error",
                detail="The server could not process the request.",
                http_status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        if response.get("Content-Type", "").startswith("application/problem+json"):
            return response
        response_data = response.data if isinstance(response.data, dict) else {}
        detail = str(response_data.get("detail", "The request could not be processed."))
        error_kind = {
            400: "validation-error",
            401: "unauthorized",
            403: "forbidden",
            404: "not-found",
            405: "method-not-allowed",
            429: "rate-limited",
        }.get(response.status_code, "internal-error")
        errors = (
            _validation_errors(response_data, "request") if response.status_code == 400 else None
        )
        return problem(
            kind=error_kind,
            title=error_kind.replace("-", " ").title(),
            detail=detail,
            http_status=response.status_code,
            errors=errors,
        )


def _iso(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None


def serialize_job(job: Job) -> dict[str, object]:
    latest = job.attempts.order_by("-attempt_number").values("trace_id").first()
    return {
        "id": str(job.id),
        "job_type": job.job_type,
        "status": job.status,
        "generation": job.generation,
        "attempt_count": job.attempt_count,
        "progress": job.progress,
        "current_step": job.current_step,
        "result": job.result,
        "error_code": job.error_code,
        "error_message": job.error_message,
        "trace_id": latest["trace_id"] if latest else None,
        "correlation_id": str(job.correlation_id),
        "created_at": _iso(job.created_at),
        "updated_at": _iso(job.updated_at),
        "started_at": _iso(job.started_at),
        "finished_at": _iso(job.finished_at),
    }


@method_decorator(csrf_protect, name="dispatch")
class DiagnosticJobCreateView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request: Request) -> Response:
        raw_key = request.headers.get("Idempotency-Key")
        if not raw_key:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key is required.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            idempotency_key = uuid.UUID(raw_key)
        except (ValueError, AttributeError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key must be a UUID.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = DiagnosticRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The diagnostic request is invalid.",
                http_status=status.HTTP_400_BAD_REQUEST,
                errors=_validation_errors(serializer.errors),
            )
        try:
            accepted = accept_diagnostic(
                mode=serializer.validated_data["mode"], idempotency_key=idempotency_key
            )
        except ValueError as exc:
            if str(exc) == "idempotency-conflict":
                return problem(
                    kind="idempotency-conflict",
                    title="Idempotency conflict",
                    detail="The Idempotency-Key was already used with a different request.",
                    http_status=status.HTTP_409_CONFLICT,
                )
            raise
        job = accepted.job
        return Response(
            {
                "job_id": str(job.id),
                "generation": job.generation,
                "status": job.status,
                "status_url": f"/api/v1/system/jobs/{job.id}",
            },
            status=status.HTTP_202_ACCEPTED,
            headers={
                "Location": f"/api/v1/system/jobs/{job.id}",
                "Cache-Control": "no-store",
            },
        )


class JobStatusView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, job_id: uuid.UUID) -> Response:
        job = Job.objects.filter(pk=job_id).first()
        if job is None:
            return problem(
                kind="job-not-found",
                title="Job not found",
                detail="The requested job does not exist.",
                http_status=status.HTTP_404_NOT_FOUND,
            )
        payload = serialize_job(job)
        if job.job_type == "MARKET_IMPORT":
            run = getattr(job, "market_import", None)
            if run is not None:
                payload["import_id"] = str(run.pk)
        elif job.job_type in AI_ANALYSIS_TYPES:
            from analysis.models import AIAnalysisRun

            run_id = (
                AIAnalysisRun.objects.filter(job_id=job_id).values_list("pk", flat=True).first()
            )
            if run_id is not None:
                payload["analysis_run_id"] = str(run_id)
        return Response(payload, headers={"Cache-Control": "no-store"})


class CsrfView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        response = Response({"csrf_token": get_token(request)})
        response["Cache-Control"] = "no-store"
        return response


def _page_params(request: Request) -> tuple[int, int] | Response:
    try:
        page = int(request.query_params.get("page", "1"))
        page_size = int(request.query_params.get("page_size", "20"))
    except ValueError:
        return problem(
            kind="validation-error",
            title="Validation error",
            detail="page and page_size must be integers.",
            http_status=400,
        )
    if page < 1 or not 1 <= page_size <= 100:
        return problem(
            kind="validation-error",
            title="Validation error",
            detail="page must be at least 1 and page_size must be between 1 and 100.",
            http_status=400,
        )
    return page, page_size


JOB_HISTORY_MAX_PAGE = 1000


JOB_TYPES = (
    "SYSTEM_DIAGNOSTIC",
    "MARKET_IMPORT",
    "SOURCE_TEST",
    "TECHNICAL_ANALYSIS",
    "AI_ANALYSIS",
    "FULL_ANALYSIS",
)
MONITORED_AGENTS = ("technical", "fundamental", "synthesis")
MONITORED_MODEL_PATTERN = r"\A[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,127}\Z"


class JobHistoryDateTimeField(serializers.DateTimeField):
    def to_internal_value(self, value: Any) -> datetime:
        try:
            parsed = parse_datetime(value) if isinstance(value, str) else None
        except ValueError:
            parsed = None
        if parsed is None or parsed.utcoffset() is None:
            raise serializers.ValidationError(
                "Provide an ISO 8601 date-time with a UTC offset.", code="invalid"
            )
        return parsed


class JobHistoryQuery(serializers.Serializer[dict[str, Any]]):
    page = serializers.IntegerField(min_value=1, max_value=JOB_HISTORY_MAX_PAGE, default=1)
    page_size = serializers.IntegerField(min_value=1, max_value=100, default=20)
    status = serializers.ChoiceField(choices=Job.Status.choices, required=False)
    active = serializers.BooleanField(required=False)
    type = serializers.ChoiceField(choices=JOB_TYPES, required=False)
    agent = serializers.ChoiceField(choices=MONITORED_AGENTS, required=False)
    model = serializers.RegexField(MONITORED_MODEL_PATTERN, required=False)
    instrument = serializers.UUIDField(required=False)
    from_date = JobHistoryDateTimeField(required=False, source="from")
    to = JobHistoryDateTimeField(required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        start, end = attrs.get("from"), attrs.get("to")
        if (start is None) != (end is None):
            raise serializers.ValidationError("Supply both from and to.")
        if (
            start is not None
            and end is not None
            and not 0 < (end - start).total_seconds() <= (timedelta(days=366).total_seconds())
        ):
            raise serializers.ValidationError("The range must increase and be at most 366 days.")
        return attrs


def serialize_job_summary(job: Job, instrument: Instrument | None) -> dict[str, object]:
    run = getattr(job, "market_import", None)
    if run is not None:
        instrument = run.instrument
    result_url = (
        f"/api/v1/imports/{run.pk}" if run is not None and run.status == "COMPLETED" else None
    )
    if job.job_type in HISTORY_ANALYSIS_TYPES and job.status == Job.Status.COMPLETED:
        run_id = getattr(job, "analysis_result_id", None)
        # Compose only the approved local URL from a valid stored identifier.
        if isinstance(run_id, str):
            try:
                result_url = f"/api/v1/analysis/runs/{uuid.UUID(run_id)}"
            except ValueError:
                pass
    return {
        "id": str(job.id),
        "job_type": job.job_type,
        "status": job.status,
        "progress": job.progress,
        "current_step": job.current_step,
        "attempt_count": job.attempt_count,
        "instrument": (
            {
                "id": str(instrument.pk),
                "ticker": instrument.ticker,
                "exchange": instrument.exchange,
            }
            if instrument is not None
            else None
        ),
        "status_url": f"/api/v1/system/jobs/{job.id}",
        "result_url": result_url,
        "created_at": _iso(job.created_at),
        "updated_at": _iso(job.updated_at),
        "started_at": _iso(job.started_at),
        "finished_at": _iso(job.finished_at),
    }


def _job_analysis_instrument_id(job: Job) -> uuid.UUID | None:
    value = getattr(job, "analysis_instrument_id", None)
    if isinstance(value, str):
        try:
            return uuid.UUID(value)
        except ValueError:
            pass
    return None


class JobListView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        raw = request.query_params
        values = raw.dict()
        allowed = {
            "page",
            "page_size",
            "status",
            "active",
            "type",
            "instrument",
            "from",
            "to",
            "agent",
            "model",
        }
        unknown = set(values) - allowed
        values.pop("from_date", None)
        if "from" in values:
            values["from_date"] = values.pop("from")
        serializer = JobHistoryQuery(data=values)
        valid = serializer.is_valid()
        if not valid or unknown or any(len(values) != 1 for _, values in raw.lists()):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Invalid or repeated job-history query parameters.",
                http_status=400,
                errors=[
                    {
                        **error,
                        "field": "from" if error["field"] == "from_date" else error["field"],
                        "message": "Invalid filter or pagination value.",
                    }
                    for error in _validation_errors(serializer.errors)
                ],
            )
        query = serializer.validated_data
        queryset = Job.objects.order_by("-created_at", "-id")
        if query.get("active"):
            queryset = queryset.filter(status__in=ACTIVE_JOB_STATES)
        for parameter, field in (
            ("status", "status"),
            ("type", "job_type"),
            ("from", "created_at__gte"),
            ("to", "created_at__lt"),
        ):
            if parameter in query:
                queryset = queryset.filter(**{field: query[parameter]})
        if "instrument" in query:
            instrument_id = query["instrument"]
            from technical_analysis.models import AnalysisRun

            analysis_for_job = AnalysisRun.objects.filter(
                job_id=OuterRef("pk"), instrument_id=instrument_id
            )
            queryset = queryset.filter(
                Q(market_import__instrument_id=instrument_id)
                | Exists(analysis_for_job)
                | Q(job_type__in=HISTORY_ANALYSIS_TYPES, payload__instrument_id=str(instrument_id))
            ).distinct()
        if "agent" in query or "model" in query:
            from llm.models import Usage

            usage = Usage.objects.filter(job_id=OuterRef("pk"))
            if "agent" in query:
                usage = usage.filter(step_key=f"analysis_{query['agent']}")
            if "model" in query:
                usage = usage.filter(Q(model=query["model"]) | Q(actual_model=query["model"]))
            queryset = queryset.filter(Exists(usage))
        queryset = (
            queryset.annotate(
                analysis_instrument_id=Case(
                    When(
                        job_type__in=HISTORY_ANALYSIS_TYPES,
                        then=KeyTextTransform("instrument_id", "payload"),
                    ),
                    output_field=CharField(),
                ),
                analysis_result_id=Case(
                    When(
                        job_type__in=HISTORY_ANALYSIS_TYPES,
                        status=Job.Status.COMPLETED,
                        then=KeyTextTransform("analysis_run_id", "result"),
                    ),
                    output_field=CharField(),
                ),
            )
            .select_related("market_import__instrument")
            .only(
                "id",
                "job_type",
                "status",
                "progress",
                "current_step",
                "attempt_count",
                "created_at",
                "updated_at",
                "started_at",
                "finished_at",
                "market_import__id",
                "market_import__job_id",
                "market_import__status",
                "market_import__instrument__ticker",
                "market_import__instrument__exchange",
            )
        )
        paginator = Paginator(queryset, query["page_size"])
        current = paginator.get_page(query["page"])
        jobs = [(job, _job_analysis_instrument_id(job)) for job in current.object_list]
        instruments = Instrument.objects.only("id", "ticker", "exchange").in_bulk(
            {instrument_id for _, instrument_id in jobs if instrument_id is not None}
        )
        filters = {
            field: raw[field]
            for field in ("status", "active", "type", "instrument", "from", "to", "agent", "model")
            if field in query
        }
        payload = _page_payload(
            request,
            current,
            paginator,
            [
                serialize_job_summary(
                    job, instruments.get(instrument_id) if instrument_id is not None else None
                )
                for job, instrument_id in jobs
            ],
            filters=filters,
            max_page=JOB_HISTORY_MAX_PAGE,
        )
        return Response(payload, headers={"Cache-Control": "no-store"})


def serialize_attempt(attempt: JobAttempt) -> dict[str, object]:
    return {
        "id": str(attempt.id),
        "job_id": str(attempt.job_id),
        "generation": attempt.generation,
        "attempt_number": attempt.attempt_number,
        "attempt_in_generation": attempt.attempt_in_generation,
        "message_id": str(attempt.message_id),
        "trigger": attempt.trigger,
        "status": attempt.status,
        "worker_id": attempt.worker_id,
        "started_at": _iso(attempt.started_at),
        "finished_at": _iso(attempt.finished_at),
        "heartbeat_at": _iso(attempt.heartbeat_at),
        "trace_id": attempt.trace_id,
        "error_code": attempt.error_code,
        "error_message": attempt.error_message,
        "duration_ms": attempt.duration_ms,
        "steps": [serialize_step(step) for step in attempt.steps.order_by("started_at", "id")],
    }


def serialize_step(step: JobStep) -> dict[str, object]:
    return {
        "id": str(step.id),
        "execution_id": str(step.execution_id),
        "job_id": str(step.job_id),
        "step_id": step.step_id,
        "step_type": step.step_type,
        "status": step.status,
        "attempt_number": step.attempt_number,
        "started_at": _iso(step.started_at),
        "finished_at": _iso(step.finished_at),
        "heartbeat_at": _iso(step.heartbeat_at),
        "trace_id": step.trace_id,
        "error_code": step.error_code,
        "error_message": step.error_message,
        "result": step.result,
    }


class ExecutionListView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, job_id: uuid.UUID) -> Response:
        if not Job.objects.filter(pk=job_id).exists():
            return problem(
                kind="job-not-found",
                title="Job not found",
                detail="The requested job does not exist.",
                http_status=404,
            )
        params = _page_params(request)
        if isinstance(params, Response):
            return params
        page, page_size = params
        paginator = Paginator(
            JobAttempt.objects.filter(job_id=job_id).order_by("-attempt_number"), page_size
        )
        current = paginator.get_page(page)
        response = Response(
            _page_payload(
                request,
                current,
                paginator,
                [serialize_attempt(attempt) for attempt in current.object_list],
            )
        )
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class JobRetryView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request: Request, job_id: uuid.UUID) -> Response:
        raw_key = request.headers.get("Idempotency-Key")
        if not raw_key:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key is required.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            idempotency_key = uuid.UUID(raw_key)
        except (ValueError, AttributeError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key must be a UUID.",
                http_status=400,
            )
        serializer = RetryRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The retry request is invalid.",
                http_status=status.HTTP_400_BAD_REQUEST,
                errors=_validation_errors(serializer.errors),
            )
        try:
            accepted = retry_job(job_id=job_id, idempotency_key=idempotency_key)
        except LookupError:
            return problem(
                kind="job-not-found",
                title="Job not found",
                detail="The requested job does not exist.",
                http_status=404,
            )
        except ValueError as exc:
            if str(exc) == "idempotency-conflict":
                return problem(
                    kind="idempotency-conflict",
                    title="Idempotency conflict",
                    detail="The Idempotency-Key was already used for another job.",
                    http_status=409,
                )
            return problem(
                kind="job-not-retryable",
                title="Job not retryable",
                detail="Only FAILED or INTERRUPTED jobs may be retried.",
                http_status=409,
            )
        body: dict[str, object] = {
            "job_id": str(accepted.job.id),
            "generation": accepted.job.generation,
            "status": accepted.job.status,
            "status_url": f"/api/v1/system/jobs/{accepted.job.id}",
        }
        if accepted.replay and accepted.response is not None:
            body = {str(key): value for key, value in accepted.response.items()}
        status_url = str(body["status_url"])
        return Response(
            body, status=202, headers={"Location": status_url, "Cache-Control": "no-store"}
        )


@method_decorator(csrf_protect, name="dispatch")
class JobCancelView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request: Request, job_id: uuid.UUID) -> Response:
        from .application import cancel_analysis_job

        try:
            uuid.UUID(request.headers.get("Idempotency-Key", ""))
        except (ValueError, AttributeError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key must be a UUID.",
                http_status=400,
            )
        if request.data != {}:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Supply an empty JSON object.",
                http_status=400,
            )
        try:
            job = cancel_analysis_job(job_id)
        except LookupError:
            return problem(
                kind="job-not-found",
                title="Job not found",
                detail="The requested job does not exist.",
                http_status=404,
            )
        except ValueError as error:
            if str(error) != "job-not-cancellable":
                raise
            return problem(
                kind="job-not-cancellable",
                title="Job not cancellable",
                detail="Only active AI and full-analysis jobs may be cancelled.",
                http_status=409,
            )
        url = f"/api/v1/system/jobs/{job.pk}"
        return Response(
            {
                "job_id": str(job.pk),
                "generation": job.generation,
                "status": job.status,
                "status_url": url,
            },
            status=202,
            headers={"Location": url, "Cache-Control": "no-store"},
        )


def _page_url(request: Request, page: int, page_size: int, filters: dict[str, str]) -> str:
    query = {"page": str(page), "page_size": str(page_size), **filters}
    return request.build_absolute_uri(f"{request.path}?{urlencode(query)}")


def _page_payload(
    request: Request,
    current: Any,
    paginator: Paginator[Any],
    results: list[dict[str, object]],
    *,
    filters: dict[str, str] | None = None,
    max_page: int | None = None,
) -> dict[str, Any]:
    return {
        "count": paginator.count,
        "next": (
            _page_url(request, current.next_page_number(), paginator.per_page, filters or {})
            if current.has_next() and (max_page is None or current.number < max_page)
            else None
        ),
        "previous": (
            _page_url(request, current.previous_page_number(), paginator.per_page, filters or {})
            if current.has_previous()
            else None
        ),
        "results": results,
    }


def _https_configured_url(name: str) -> str | None:
    value = os.getenv(name, "").strip()
    if not value:
        return None
    candidate = value if "://" in value else f"https://{value}"
    parsed = urlparse(candidate)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        return None
    return candidate.rstrip("/")


class LinksView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        app_base = _https_configured_url("APP_DOMAIN") or f"https://{request.get_host()}"
        response = Response(
            {
                "grafana": _https_configured_url("GRAFANA_DOMAIN"),
                "jaeger": _https_configured_url("JAEGER_DOMAIN"),
                "kafka_ui": _https_configured_url("KAFKA_UI_DOMAIN"),
                "swagger": f"{app_base}/api/docs/",
            }
        )
        response["Cache-Control"] = "no-store"
        return response


_OPENAPI_PATH = Path(__file__).resolve().parent.parent / "docs" / "openapi.yaml"
_SWAGGER_HTML = """<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>tr[A]d[I]ng API</title>
    <link rel="stylesheet" href="https://unpkg.com/swagger-ui-dist@5.11.10/swagger-ui.css"
      integrity="sha384-H/0BRJAt4dZN0emsA7KWNBXSR7MAz3EbpckPsfkxP0pn7zYIZbH087mKXFoBkXNw"
      crossorigin="anonymous" />
  </head>
  <body>
    <div id="swagger-ui"></div>
    <script nonce="__CSP_NONCE__" src="https://unpkg.com/swagger-ui-dist@5.11.10/swagger-ui-bundle.js"
      integrity="sha384-THRlGlnTX4frr3EheVZKSC7X333dY+pLyqg5uRY4ODuk0W8EFH86TmVQPGMA6Yjn"
      crossorigin="anonymous"></script>
    <script nonce="__CSP_NONCE__">
      (async () => {
        const csrf = await fetch("/api/v1/system/csrf", {credentials: "same-origin"}).then((r) => r.json());
        window.ui = SwaggerUIBundle({
          url: "/api/schema/",
          dom_id: "#swagger-ui",
          requestInterceptor: (request) => {
            request.credentials = "same-origin";
            if (["POST", "PUT", "PATCH", "DELETE"].includes(request.method.toUpperCase())) {
              request.headers["X-CSRFToken"] = csrf.csrf_token;
            }
            return request;
          },
        });
      })();
    </script>
  </body>
</html>
"""


class OpenApiSchemaView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        del request
        schema = json.loads(json.dumps(_load_openapi_schema()))
        return Response(schema, content_type="application/json")


class SwaggerDocsView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> HttpResponse:
        del request
        import secrets

        nonce = secrets.token_urlsafe(16)
        response = HttpResponse(
            _SWAGGER_HTML.replace("__CSP_NONCE__", nonce),
            content_type="text/html; charset=utf-8",
        )
        response["Cache-Control"] = "no-store"
        response["X-Content-Type-Options"] = "nosniff"
        response["Content-Security-Policy"] = (
            f"default-src 'none'; script-src 'self' 'nonce-{nonce}' https://unpkg.com; "
            "style-src 'self' https://unpkg.com; connect-src 'self'; img-src 'self' data:"
        )
        return response


def _load_openapi_schema() -> dict[str, Any]:
    import yaml

    return cast(dict[str, Any], yaml.safe_load(_OPENAPI_PATH.read_text(encoding="utf-8")))
