"""Bounded HTTP contracts for evidence-backed analysis and accounted model usage."""

from __future__ import annotations

import calendar
import math
from collections.abc import Mapping
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, cast
from uuid import UUID

from django.conf import settings
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from pydantic import ValidationError
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.models import Job
from jobs.presentation import ContractAPIView, _validation_errors, problem
from llm.budget import BudgetLimits, BudgetPeriodStatus, budget_status
from llm.configuration import RouterConfig
from llm.models import CallPayload, Usage
from llm.router import AccountedRouter, ModelExecutionError
from technical_analysis.presentation import (
    AnalysisConfigurationView,
    AnalysisRunView,
    AnalysisSnapshotView,
    JsonIntegerField,
    TechnicalRunSerializer,
)
from technical_analysis.models import AnalysisRun

from .application import resolve_admission_route
from .capture import FullCaptureRequest
from .evidence import ROLES, EvidenceBundle, IndicatorEvidence
from .models import AIAnalysisRun, ReportEffect, TechnicalEffect

_HISTORY_DAYS = {"5m": 30, "15m": 60, "1h": 366, "1D": 1827}


class _StrictFields:
    def _reject_unknown(self, data: object, fields: Mapping[str, object]) -> None:
        if isinstance(data, Mapping) and set(data) - set(fields):
            raise serializers.ValidationError(
                {"non_field_errors": ["Unrecognized analysis request fields."]}
            )


class _JsonTemperatureField(serializers.FloatField):
    def to_internal_value(self, data: Any) -> float:
        if type(data) not in (int, float):
            self.fail("invalid")
        try:
            value = super().to_internal_value(data)
        except OverflowError:
            self.fail("invalid")
            return 0.0  # DRF's fail() stub does not indicate that it always raises.
        if not math.isfinite(value):
            self.fail("invalid")
        return value


class ModelOverrideSerializer(_StrictFields, serializers.Serializer[dict[str, Any]]):
    route = serializers.RegexField(r"\A[A-Za-z0-9][A-Za-z0-9_.:-]{0,47}\Z", required=False)
    temperature = _JsonTemperatureField(min_value=0, max_value=2, required=False)
    max_output_tokens = JsonIntegerField(min_value=1, max_value=16384, required=False)

    def to_internal_value(self, data: Any) -> dict[str, Any]:
        self._reject_unknown(data, self.fields)
        return cast(dict[str, Any], super().to_internal_value(data))


class AIRunSerializer(_StrictFields, serializers.Serializer[dict[str, Any]]):
    instrument_id = serializers.UUIDField()
    technical_run_id = serializers.UUIDField()
    agents = serializers.ListField(
        child=serializers.ChoiceField(choices=ROLES), min_length=1, max_length=3, required=False
    )
    model_overrides = serializers.DictField(child=ModelOverrideSerializer(), required=False)
    configuration = serializers.DictField(required=False)

    def to_internal_value(self, data: Any) -> dict[str, Any]:
        self._reject_unknown(data, self.fields)
        return cast(dict[str, Any], super().to_internal_value(data))

    def validate_model_overrides(
        self, value: dict[str, dict[str, Any]]
    ) -> dict[str, dict[str, Any]]:
        if not set(value).issubset(ROLES):
            raise serializers.ValidationError("Only configured analysis roles accept overrides.")
        return value

    def validate_configuration(self, value: dict[str, Any]) -> dict[str, Any]:
        from technical_analysis.presentation import _validate_paired_configuration

        return _validate_paired_configuration(value)


class FullRunSerializer(TechnicalRunSerializer, AIRunSerializer):
    technical_run_id = None  # type: ignore[assignment]  # Omit the AI-only selector.
    history_days = JsonIntegerField(min_value=1, max_value=1827, required=False)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        start, end = attrs.get("from"), attrs.get("to")
        days = attrs.get("history_days")
        maximum = _HISTORY_DAYS[attrs["interval"]]
        now = timezone.now()
        if (start is None) != (end is None):
            raise serializers.ValidationError("from_date and to_date must be supplied together.")
        if start is None:
            days = days if days is not None else min(90, maximum)
            if days > maximum:
                raise serializers.ValidationError("History exceeds the interval limit.")
            attrs["history_days"] = days
            start, end = now - timedelta(days=days), now
        elif (
            end is None
            or days is not None
            or not start < end <= now
            or end - start > timedelta(days=maximum)
        ):
            raise serializers.ValidationError("Use one supported history or explicit date range.")
        attrs["from"], attrs["to"] = start, end
        # The technical serializer also validates selected indicator parameters.
        from technical_analysis.indicators import registry

        attrs.setdefault("indicators", {key: dict(spec.defaults) for key, spec in registry.items()})
        return attrs


def _uncached(data: object, *, status: int = 200) -> Response:
    return Response(data, status=status, headers={"Cache-Control": "no-store"})


def _problem(kind: str, detail: str, status: int) -> Response:
    return problem(
        kind=kind, title=kind.replace("-", " ").capitalize(), detail=detail, http_status=status
    )


_ADMISSION_ERRORS = {
    "ANALYSIS_INVALID_REQUEST": ("validation-error", "Invalid analysis request.", 400),
    "ANALYSIS_INVALID_ROLES": ("validation-error", "Invalid role selection or dependencies.", 400),
    "ANALYSIS_INVALID_EVIDENCE": (
        "invalid-evidence",
        "Select a completed technical run for the same instrument.",
        400,
    ),
    "LLM_NOT_CONFIGURED": ("llm-not-configured", "Model execution is not configured.", 503),
    "LLM_INVALID_ROUTE": ("validation-error", "The model route is not allowed.", 400),
    "LLM_INVALID_PARAMETERS": ("validation-error", "Model parameters are out of range.", 400),
    "LLM_BUDGET_EXCEEDED": ("llm-budget-exhausted", "The model budget is exhausted.", 429),
}


@method_decorator(csrf_protect, name="dispatch")
class AIRunCreateView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()
    full = False

    def post(self, request: Request) -> Response:
        from .application import AnalysisAdmissionError, AnalysisOverride, accept_analysis

        try:
            key = UUID(request.headers.get("Idempotency-Key", ""))
        except (ValueError, AttributeError):
            return _problem("validation-error", "Idempotency-Key must be a UUID.", 400)
        serializer = (FullRunSerializer if self.full else AIRunSerializer)(data=request.data)
        if not serializer.is_valid():
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The analysis request is invalid.",
                http_status=400,
                errors=[
                    {
                        "field": error["field"]
                        if error["field"] in serializer.fields
                        else "request",
                        "code": error["code"],
                        "message": "Invalid analysis request value.",
                    }
                    for error in _validation_errors(serializer.errors)
                ],
            )
        payload = serializer.validated_data
        instrument_id: UUID = payload["instrument_id"]
        try:
            full_request = (
                FullCaptureRequest(
                    instrument_id=instrument_id,
                    interval=payload["interval"],
                    start=payload["from"],
                    end=payload["to"],
                    indicators=payload["indicators"],
                )
                if self.full
                else None
            )
            accepted = accept_analysis(
                job_type="FULL_ANALYSIS" if self.full else "AI_ANALYSIS",
                instrument_id=instrument_id,
                idempotency_key=key,
                technical_run_id=payload.get("technical_run_id"),
                full_request=full_request,
                history_days=payload.get("history_days"),
                selected_roles=tuple(payload.get("agents", ROLES)),
                overrides={
                    role: AnalysisOverride(**override)
                    for role, override in payload.get("model_overrides", {}).items()
                },
                configuration=payload.get("configuration"),
            )
        except LookupError:
            return _problem("instrument-not-found", "The requested instrument does not exist.", 404)
        except AnalysisAdmissionError as error:
            return _problem(
                *_ADMISSION_ERRORS.get(
                    str(error), ("analysis-unavailable", "Analysis could not be accepted.", 503)
                )
            )
        except ValidationError:
            return _problem("validation-error", "Invalid analysis request.", 400)
        except ValueError as error:
            if str(error) != "idempotency-conflict":
                raise
            return _problem(
                "idempotency-conflict",
                "The Idempotency-Key was already used with a different request.",
                409,
            )
        job = accepted.job
        url = f"/api/v1/system/jobs/{job.pk}"
        body: dict[str, object] = {
            "job_id": str(job.pk),
            "generation": job.generation,
            "status": job.status,
            "status_url": url,
        }
        if accepted.replay and accepted.response is not None:
            body = {key: accepted.response[key] for key in body}
        result = _uncached(body, status=202)
        result["Location"] = str(body["status_url"])
        return result


class FullRunCreateView(AIRunCreateView):
    full = True

    def get(self, request: Request) -> Response:
        raw_limit = request.query_params.get("limit", "25")
        raw_offset = request.query_params.get("offset", "0")
        try:
            limit, offset = int(raw_limit), int(raw_offset)
        except ValueError:
            return _problem("validation-error", "limit and offset are invalid.", 400)
        if not 1 <= limit <= 100 or offset < 0:
            return _problem(
                "validation-error", "limit must be 1..100 and offset non-negative.", 400
            )
        allowed = {"instrument_id", "interval", "limit", "offset", "status", "type", "from", "to"}
        if not set(request.query_params).issubset(allowed) or any(
            len(values) != 1 for _, values in request.query_params.lists()
        ):
            return _problem("validation-error", "The analysis history query is invalid.", 400)
        runs = AnalysisRun.objects.select_related("instrument", "input_snapshot").order_by(
            "-created_at", "-id"
        )
        instrument_id = request.query_params.get("instrument_id")
        if instrument_id:
            try:
                UUID(instrument_id)
            except ValueError:
                return _problem("validation-error", "instrument_id is invalid.", 400)
            runs = runs.filter(instrument_id=instrument_id)
        interval = request.query_params.get("interval")
        if interval:
            if interval not in {"5m", "15m", "1h", "1D"}:
                return _problem("validation-error", "interval is invalid.", 400)
            runs = runs.filter(input_snapshot__interval=interval)
        status_filter = request.query_params.get("status")
        if status_filter:
            valid_statuses = {choice for choice, _ in AnalysisRun.Status.choices}
            if status_filter not in valid_statuses:
                return _problem("validation-error", "status is invalid.", 400)
            runs = runs.filter(status=status_filter)
        type_filter = request.query_params.get("type")
        if type_filter:
            if type_filter not in {"TECHNICAL_ANALYSIS", "FULL_ANALYSIS"}:
                return _problem("validation-error", "type is invalid.", 400)
            runs = runs.filter(job__job_type=type_filter)
        parsed_bounds: dict[str, datetime] = {}
        for name in ("from", "to"):
            value = request.query_params.get(name)
            if value:
                try:
                    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                except ValueError:
                    return _problem("validation-error", f"{name} is invalid.", 400)
                if parsed.tzinfo is None or parsed.utcoffset() is None:
                    return _problem("validation-error", f"{name} must include a timezone.", 400)
                parsed_bounds[name] = parsed
        if (
            "from" in parsed_bounds
            and "to" in parsed_bounds
            and parsed_bounds["from"] >= parsed_bounds["to"]
        ):
            return _problem("validation-error", "from must be before to.", 400)
        if "from" in parsed_bounds:
            runs = runs.filter(created_at__gte=parsed_bounds["from"])
        if "to" in parsed_bounds:
            runs = runs.filter(created_at__lt=parsed_bounds["to"])
        rows = list(runs[offset : offset + limit + 1])
        return Response(
            {
                "results": [
                    {
                        "id": str(run.id),
                        "instrument_id": str(run.instrument_id),
                        "ticker": run.instrument.ticker,
                        "interval": run.input_snapshot.interval,
                        "status": run.status,
                        "configuration": run.effective_config,
                        "created_at": run.created_at.isoformat(),
                        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
                        "detail_url": f"/api/v1/analysis/runs/{run.id}",
                        "snapshot_url": f"/api/v1/analysis/runs/{run.id}/snapshot",
                    }
                    for run in rows[:limit]
                ],
                "offset": offset,
                "limit": limit,
                "has_more": len(rows) > limit,
                "next_offset": offset + limit if len(rows) > limit else None,
            },
            headers={"Cache-Control": "no-store"},
        )


class ExtendedAnalysisConfigurationView(AnalysisConfigurationView):
    def get(self, request: Request) -> Response:
        response = super().get(request)
        config: RouterConfig = settings.LLM_ROUTER_CONFIG
        ai_status = "NOT_CONFIGURED"
        router = AccountedRouter(config)
        ready_agents = []
        for role in ROLES:
            try:
                resolve_admission_route(router, role)
            except ModelExecutionError:
                continue
            ready_agents.append(role)
        override_available = any(
            config.routes[alias].credential_available_for_admission()
            for alias in config.override_routes
        )
        if ready_agents or override_available:
            periods = budget_status(BudgetLimits(config.daily_usd, config.monthly_usd))
            if min(periods.daily.remaining_usd, periods.monthly.remaining_usd) <= 0:
                ai_status = "BUDGET_BLOCKED"
            elif len(ready_agents) == len(ROLES):
                ai_status = "READY"
        response.data["ai"] = {
            "status": ai_status,
            "agents": ROLES,
            "ready_agents": ready_agents,
            "routing_version": config.fingerprint,
            "full_history_days_max": _HISTORY_DAYS,
            "models": [
                {
                    "alias": alias,
                    "provider": route.provider,
                    "model": route.model,
                    "temperature": route.temperature,
                    "max_output_tokens": route.max_output_tokens,
                    "override_allowed": alias in config.override_routes,
                    "available": route.credential_available_for_admission(),
                }
                for alias, route in sorted(config.routes.items())
            ],
        }
        return response


def _analysis_run(run_id: UUID) -> AIAnalysisRun | None:
    return AIAnalysisRun.objects.select_related("input_snapshot").filter(pk=run_id).first()


def _ai_metadata(run: AIAnalysisRun, evidence: EvidenceBundle) -> dict[str, object]:
    return {
        "kind": "FULL_ANALYSIS" if evidence.mode == "FULL" else "AI_ANALYSIS",
        "job_id": str(run.job_id),
        "instrument_id": str(run.input_snapshot.instrument_id),
    }


def _indicator_metadata(items: tuple[IndicatorEvidence, ...]) -> list[dict[str, object]]:
    return [
        {
            "ref": item.ref,
            "available": item.has_values,
            "latest_value": item.values[-1] if item.values else None,
            **item.model_dump(mode="json", exclude={"values"}),
        }
        for item in items
    ]


class ExtendedAnalysisRunView(AnalysisRunView):
    def get(self, request: Request, run_id: UUID) -> Response:
        run = _analysis_run(run_id)
        if run is None:
            return super().get(request, run_id)
        job = Job.objects.filter(pk=run.job_id).only("status", "finished_at", "result").first()
        if job is None:
            return _problem("not-found", "The analysis run was not found.", 404)
        evidence = EvidenceBundle.model_validate(run.input_snapshot.evidence)
        report = (
            ReportEffect.objects.filter(run=run).values_list("validated_report", flat=True).first()
            if job.status == Job.Status.COMPLETED
            else None
        )
        outcome = (job.result or {}).get("outcome") if job.status == Job.Status.COMPLETED else None
        indicators = evidence.indicators
        if evidence.mode == "FULL":
            technical = (
                TechnicalEffect.objects.filter(run=run).values_list("indicators", flat=True).first()
            )
            if technical is not None:
                indicators = tuple(IndicatorEvidence.model_validate(row) for row in technical)
        return _uncached(
            {
                **_ai_metadata(run, evidence),
                "id": str(run.pk),
                "snapshot_id": str(run.input_snapshot_id),
                "status": job.status,
                "outcome": outcome if outcome in ("COMPLETED", "INSUFFICIENT_DATA") else None,
                "config": run.input_snapshot.effective_config,
                "report": report,
                "created_at": run.created_at.isoformat(),
                "finished_at": job.finished_at.isoformat() if job.finished_at else None,
                "usage_url": f"/api/v1/analysis/runs/{run.pk}/usage",
                "technical_indicators": _indicator_metadata(indicators),
            }
        )


class ExtendedAnalysisSnapshotView(AnalysisSnapshotView):
    def get(self, request: Request, run_id: UUID) -> Response:
        run = _analysis_run(run_id)
        if run is None:
            return super().get(request, run_id)
        try:
            offset = int(request.query_params.get("offset", "0"))
            limit = int(request.query_params.get("limit", "100"))
        except ValueError:
            offset, limit = -1, -1
        if (
            offset < 0
            or not 1 <= limit <= 500
            or not set(request.query_params).issubset({"offset", "limit"})
            or any(len(values) != 1 for _, values in request.query_params.lists())
        ):
            return _problem(
                "validation-error", "Use a non-negative offset and a limit of 1–500.", 400
            )
        evidence = EvidenceBundle.model_validate(run.input_snapshot.evidence)
        snapshot = run.input_snapshot
        source = evidence.technical_source
        if source is not None:
            candles: list[object] = list(source.candles[offset : offset + limit])
            total = len(source.candles)
        else:
            candles = [
                row.model_dump(mode="json") for row in evidence.candles[offset : offset + limit]
            ]
            total = len(evidence.candles)
        return _uncached(
            {
                **_ai_metadata(run, evidence),
                "id": str(snapshot.pk),
                "content_hash": snapshot.content_hash,
                "interval": evidence.interval,
                "requested_from": evidence.requested_from.isoformat(),
                "requested_to": evidence.requested_to.isoformat(),
                "coverage": evidence.coverage,
                "technical_source": (
                    {
                        "run_id": str(source.run_id),
                        "snapshot_id": str(source.snapshot_id),
                        "content_hash": source.snapshot_hash,
                        "provenance": source.provenance,
                    }
                    if source
                    else None
                ),
                "facts": [
                    {"ref": fact.ref, **fact.model_dump(mode="json")} for fact in evidence.facts
                ],
                "indicators": _indicator_metadata(evidence.indicators),
                "candles": candles,
                "offset": offset,
                "limit": limit,
                "total": total,
            }
        )


def _usd(value: Decimal | None) -> str | None:
    return format(value, "f") if value is not None else None


def _budget_period(period: BudgetPeriodStatus, *, monthly: bool) -> dict[str, object]:
    start = period.starts_on
    days = calendar.monthrange(start.year, start.month)[1] if monthly else 1
    return {
        "starts_on": start.isoformat(),
        "ends_on": (start + timedelta(days=days)).isoformat(),
        "limit_usd": _usd(period.limit_usd),
        "reserved_usd": _usd(period.reserved_usd),
        "spent_usd": _usd(period.spent_usd),
        "uncertain_usd": _usd(period.uncertain_usd),
        "remaining_usd": _usd(period.remaining_usd),
    }


class LLMBudgetView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        del request
        config: RouterConfig = settings.LLM_ROUTER_CONFIG
        periods = budget_status(BudgetLimits(config.daily_usd, config.monthly_usd))
        return _uncached(
            {
                "currency": "USD",
                "daily": _budget_period(periods.daily, monthly=False),
                "monthly": _budget_period(periods.monthly, monthly=True),
            }
        )


def _usage_metadata(usage: Usage) -> dict[str, object]:
    return {
        "id": str(usage.invocation_id),
        "job_id": str(usage.job_id),
        "run_id": str(usage.run_id),
        "step_key": usage.step_key,
        "generation": usage.generation,
        "attempt": usage.attempt,
        "route_index": usage.route_index,
        "provider": usage.provider,
        "model": usage.model,
        "actual_model": usage.actual_model,
        "trace_id": usage.trace_id,
        "config_version": usage.config_version,
        "pricing_version": usage.pricing_version,
        "outcome": usage.status,
        "reserved_usd": _usd(usage.reserved_usd),
        "cost_usd": _usd(usage.settled_usd),
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "duration_ms": usage.duration_ms,
        "created_at": usage.created_at.isoformat(),
        "finished_at": usage.finished_at.isoformat() if usage.finished_at else None,
    }


class LLMUsageView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, usage_id: UUID) -> Response:
        del request
        usage = Usage.objects.filter(pk=usage_id).first()
        if usage is None:
            return _problem("not-found", "The model call was not found.", 404)
        payload = CallPayload.objects.filter(
            usage_id=usage_id, expires_at__gt=timezone.now()
        ).first()
        return _uncached(
            {
                **_usage_metadata(usage),
                "payload_status": "AVAILABLE" if payload else "EXPIRED_OR_NOT_RETAINED",
                "payload": (
                    {
                        "instructions": payload.instructions,
                        "input": payload.input,
                        "output": payload.output,
                        "expires_at": payload.expires_at.isoformat(),
                    }
                    if payload
                    else None
                ),
            }
        )


class AnalysisRunUsageView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, run_id: UUID) -> Response:
        run = _analysis_run(run_id)
        if run is None:
            return _problem("not-found", "The analysis run was not found.", 404)
        try:
            offset = int(request.query_params.get("offset", "0"))
            limit = int(request.query_params.get("limit", "20"))
        except ValueError:
            offset, limit = -1, -1
        if (
            not 0 <= offset <= 10000
            or not 1 <= limit <= 100
            or not set(request.query_params).issubset({"offset", "limit"})
            or any(len(values) != 1 for _, values in request.query_params.lists())
        ):
            return _problem("validation-error", "Use offset 0–10000 and limit 1–100.", 400)
        rows = list(
            Usage.objects.filter(run_id=run_id, job_id=run.job_id).order_by(
                "-created_at", "-invocation_id"
            )[offset : offset + limit + 1]
        )
        return _uncached(
            {
                "results": [_usage_metadata(row) for row in rows[:limit]],
                "next_offset": offset + limit
                if len(rows) > limit and offset + limit <= 10000
                else None,
            }
        )
