"""Admission of approved AI-only and full jobs through the common Job Registry."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.utils import timezone
from pydantic import ValidationError

from analysis.adapters import TechnicalReadAdapter
from analysis.capture import FullCaptureRequest
from analysis.evidence import ROLES, Role
from analysis.persistence import EffectiveRunConfig, RouteSnapshot
from analysis.prompts import prompt_version
from analysis.results import selected_roles as validate_roles
from jobs.application import AcceptedJob, accept_ai_or_full_job
from llm.router import AccountedRouter, EffectiveRoute, ModelExecutionError
from market_data.analysis_port import instrument_exists
from technical_analysis.indicators import calculate

AnalysisJobType = Literal["AI_ANALYSIS", "FULL_ANALYSIS"]
ANALYSIS_STEP = "analysis_execution"
_MAX_HISTORY_DAYS = {"5m": 30, "15m": 60, "1h": 366, "1D": 1827}


class AnalysisAdmissionError(ValueError):
    """Stable public code with no request, configuration, or credential content."""


@dataclass(frozen=True)
class AnalysisOverride:
    route: str | None = None
    temperature: float | None = None
    max_output_tokens: int | None = None


def resolve_admission_route(
    router: AccountedRouter, role: Role, override: AnalysisOverride = AnalysisOverride()
) -> EffectiveRoute:
    effective = router.resolve(
        role=role,
        task=f"{role}_analysis",
        override=override.route,
        temperature=override.temperature,
        max_output_tokens=override.max_output_tokens,
        require_credential=False,
    )
    if not router.config.routes[effective.route].credential_available_for_admission():
        raise ModelExecutionError("LLM_NOT_CONFIGURED")
    return effective


def accept_analysis(
    *,
    job_type: AnalysisJobType,
    instrument_id: UUID,
    idempotency_key: UUID,
    technical_run_id: UUID | None = None,
    full_request: FullCaptureRequest | None = None,
    history_days: int | None = None,
    selected_roles: tuple[Role, ...] = ROLES,
    overrides: Mapping[Role, AnalysisOverride] | None = None,
    configuration: Mapping[str, object] | None = None,
) -> AcceptedJob:
    selected = overrides or {}
    try:
        roles = validate_roles(selected_roles)
    except ValueError:
        raise AnalysisAdmissionError("ANALYSIS_INVALID_ROLES") from None
    if not set(selected).issubset(roles):
        raise AnalysisAdmissionError("ANALYSIS_INVALID_ROLES")
    if job_type == "AI_ANALYSIS":
        if technical_run_id is None or full_request is not None or history_days is not None:
            raise AnalysisAdmissionError("ANALYSIS_INVALID_REQUEST")
    elif job_type == "FULL_ANALYSIS":
        if full_request is None or full_request.instrument_id != instrument_id or technical_run_id:
            raise AnalysisAdmissionError("ANALYSIS_INVALID_REQUEST")
        if history_days is not None and (
            type(history_days) is not int
            or not 1 <= history_days <= _MAX_HISTORY_DAYS[full_request.interval]
            or (full_request.end - full_request.start).total_seconds() != history_days * 86400
        ):
            raise AnalysisAdmissionError("ANALYSIS_INVALID_REQUEST")
        try:
            for indicator, params in full_request.indicators.items():
                calculate(indicator, (), params)
            if (
                full_request.end > timezone.now()
                or (full_request.end - full_request.start).total_seconds()
                > _MAX_HISTORY_DAYS[full_request.interval] * 86400
            ):
                raise ValueError
        except (KeyError, ValueError):
            raise AnalysisAdmissionError("ANALYSIS_INVALID_REQUEST") from None
    else:
        raise AnalysisAdmissionError("ANALYSIS_INVALID_REQUEST")
    payload: dict[str, object] = {
        "instrument_id": str(instrument_id),
        "technical_run_id": str(technical_run_id) if technical_run_id else None,
        "full_request": full_request.model_dump(mode="json") if full_request else None,
        "history_days": history_days,
        "selected_roles": list(roles),
        "overrides": {
            name: {
                "route": override.route,
                "temperature": override.temperature,
                "max_output_tokens": override.max_output_tokens,
            }
            for name, override in selected.items()
        },
        "configuration": dict(configuration) if configuration is not None else None,
    }

    def freeze_config() -> dict[str, object]:
        if not instrument_exists(instrument_id):
            raise LookupError("instrument-not-found")
        if technical_run_id:
            try:
                technical = TechnicalReadAdapter().completed(technical_run_id)
            except ValueError:
                raise AnalysisAdmissionError("ANALYSIS_INVALID_EVIDENCE") from None
            if technical is None or technical.instrument_id != instrument_id:
                raise AnalysisAdmissionError("ANALYSIS_INVALID_EVIDENCE")
        router = AccountedRouter(settings.LLM_ROUTER_CONFIG)
        routes: dict[Role, RouteSnapshot] = {}
        try:
            for role in roles:
                route = resolve_admission_route(
                    router, role, selected.get(role, AnalysisOverride())
                )
                primary = router.config.routes[route.route]
                routes[role] = RouteSnapshot(
                    primary=route.route,
                    fallback=(primary.fallback,) if primary.fallback is not None else (),
                    temperature=Decimal(str(route.temperature)),
                    max_output_tokens=route.max_output_tokens or primary.max_output_tokens,
                )
            return EffectiveRunConfig(
                selected_roles=roles,
                routing_version=router.config.fingerprint,
                prompt_version=prompt_version(),
                routes=routes,
            ).model_dump(mode="json")
        except ModelExecutionError as error:
            raise AnalysisAdmissionError(str(error)) from None
        except ValidationError:
            raise AnalysisAdmissionError("ANALYSIS_INVALID_REQUEST") from None

    return accept_ai_or_full_job(
        job_type=job_type,
        payload=payload,
        idempotency_key=idempotency_key,
        freeze_config=freeze_config,
    )
