"""Atomic, fenced persistence for immutable AI/full inputs and report effects."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from django.db import transaction
from pydantic import Field, JsonValue, TypeAdapter, field_validator, model_validator

from analysis.evidence import EvidenceBundle, FrozenModel, Identifier, IndicatorEvidence, Role
from analysis.models import AIAnalysisRun, AgentEffect, InputSnapshot, ReportEffect, TechnicalEffect
from analysis.results import (
    AgentReport,
    InvalidReport,
    build_final_report,
    selected_roles,
    validate_agent_result,
)

Fence = Callable[[], None]
_Indicators = TypeAdapter(tuple[IndicatorEvidence, ...])
_ModelIdentifier = TypeAdapter(Identifier)


class EffectConflict(ValueError):
    """An accepted logical effect was replayed with different immutable data."""


class RouteSnapshot(FrozenModel):
    primary: Identifier
    fallback: tuple[Identifier, ...] = Field(default=(), max_length=4)
    temperature: Annotated[Decimal, Field(ge=0, le=2, allow_inf_nan=False)]
    max_output_tokens: Annotated[int, Field(gt=0, le=32_768)]


class EffectiveRunConfig(FrozenModel):
    selected_roles: tuple[Role, ...] = Field(min_length=1, max_length=3)
    routing_version: Identifier
    prompt_version: Identifier
    routes: dict[Role, RouteSnapshot] = Field(default_factory=dict, max_length=3)

    @field_validator("selected_roles")
    @classmethod
    def order_roles(cls, value: tuple[Role, ...]) -> tuple[Role, ...]:
        return selected_roles(value)

    @model_validator(mode="after")
    def configured_roles_only(self) -> EffectiveRunConfig:
        if set(self.routes) != set(self.selected_roles):
            raise ValueError("one effective route must be frozen per selected role")
        return self


def _digest(*data: JsonValue) -> str:
    content = json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def load_run(job_id: UUID) -> AIAnalysisRun | None:
    return AIAnalysisRun.objects.select_related("input_snapshot").filter(job_id=job_id).first()


def load_snapshot(job_id: UUID) -> EvidenceBundle | None:
    run = load_run(job_id)
    return EvidenceBundle.model_validate(run.input_snapshot.evidence) if run is not None else None


def _require_run(job_id: UUID) -> AIAnalysisRun:
    run = load_run(job_id)
    if run is None:
        raise AIAnalysisRun.DoesNotExist("analysis run does not exist")
    return run


@transaction.atomic
def freeze_inputs(
    job_id: UUID, evidence: EvidenceBundle, config: EffectiveRunConfig, *, fence: Fence
) -> AIAnalysisRun:
    """The callback locks and verifies the caller's current Job Registry execution."""
    fence()
    if evidence.mode == "FULL" and evidence.indicators:
        raise ValueError("freeze the exact full inputs before calculating indicators")
    encoded = evidence.model_dump(mode="json")
    effective = config.model_dump(mode="json")
    digest = _digest(encoded, effective)
    run = load_run(job_id)
    if run is not None:
        if run.input_snapshot.content_hash != digest:
            raise EffectConflict("analysis inputs were already frozen")
        return run
    snapshot = InputSnapshot.objects.create(
        instrument_id=evidence.instrument.id,
        evidence=encoded,
        effective_config=effective,
        content_hash=digest,
    )
    return AIAnalysisRun.objects.create(job_id=job_id, input_snapshot=snapshot)


@transaction.atomic
def persist_technical_effect(
    job_id: UUID, indicators: tuple[IndicatorEvidence, ...], *, fence: Fence
) -> TechnicalEffect:
    """Store the pure 1C calculation result already computed over this frozen snapshot."""
    fence()
    run = _require_run(job_id)
    evidence = EvidenceBundle.model_validate(run.input_snapshot.evidence)
    version_map = {indicator.key: indicator.version for indicator in indicators}
    if (
        evidence.mode != "FULL"
        or len(version_map) != len(indicators)
        or version_map != evidence.algorithm_versions
        or {indicator.key: indicator.parameters for indicator in indicators}
        != evidence.selected_indicators
    ):
        raise EffectConflict("technical outputs do not match frozen analysis configuration")
    payload: list[JsonValue] = [
        item.model_dump(mode="json") for item in sorted(indicators, key=lambda item: item.key)
    ]
    content_hash = _digest(run.input_snapshot.content_hash, payload)
    effect, created = TechnicalEffect.objects.get_or_create(
        run=run, defaults={"indicators": payload, "content_hash": content_hash}
    )
    if not created and effect.content_hash != content_hash:
        raise EffectConflict("technical outputs were already accepted")
    return effect


def _report_evidence(run: AIAnalysisRun) -> EvidenceBundle:
    evidence = EvidenceBundle.model_validate(run.input_snapshot.evidence)
    if evidence.mode == "AI_ONLY":
        return evidence
    calculated = TechnicalEffect.objects.get(run=run)
    return evidence.model_copy(
        update={"indicators": _Indicators.validate_python(calculated.indicators)}
    )


def report_evidence(job_id: UUID) -> EvidenceBundle:
    return _report_evidence(_require_run(job_id))


def load_agent_result(job_id: UUID, role: Role) -> AgentEffect | None:
    return AgentEffect.objects.filter(run__job_id=job_id, role=role).first()


@transaction.atomic
def persist_agent_result(
    job_id: UUID, role: Role, raw: str, *, effective_model: str, fence: Fence
) -> AgentEffect:
    fence()
    run = _require_run(job_id)
    config = EffectiveRunConfig.model_validate(run.input_snapshot.effective_config)
    if role not in config.selected_roles:
        raise InvalidReport
    if (
        role == "synthesis"
        and AgentEffect.objects.filter(run=run, role__in=("technical", "fundamental")).count() != 2
    ):
        raise InvalidReport
    safe_model = _ModelIdentifier.validate_python(effective_model)
    report = validate_agent_result(raw, role=role, evidence=_report_evidence(run))
    payload = report.model_dump(mode="json")
    content_hash = _digest(run.input_snapshot.content_hash, safe_model, payload)
    effect, created = AgentEffect.objects.get_or_create(
        run=run,
        role=role,
        defaults={
            "effective_model": safe_model,
            "validated_report": payload,
            "content_hash": content_hash,
        },
    )
    if not created and effect.content_hash != content_hash:
        raise EffectConflict("agent output was already accepted")
    return effect


@transaction.atomic
def finalize_report(job_id: UUID, *, fence: Fence) -> ReportEffect:
    fence()
    run = _require_run(job_id)
    config = EffectiveRunConfig.model_validate(run.input_snapshot.effective_config)
    effects = AgentEffect.objects.filter(run=run).values_list("validated_report", flat=True)
    parsed = [AgentReport.model_validate(payload) for payload in effects]
    report = build_final_report(
        _report_evidence(run),
        roles=config.selected_roles,
        reports={row.role: row for row in parsed},
    )
    payload = report.model_dump(mode="json")
    content_hash = _digest(run.input_snapshot.content_hash, payload)
    final, created = ReportEffect.objects.get_or_create(
        run=run, defaults={"validated_report": payload, "content_hash": content_hash}
    )
    if not created and final.content_hash != content_hash:
        raise EffectConflict("final report was already accepted")
    return final
