"""Structured, evidence-bound model results for the AI analysis workflow."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, ValidationError, field_validator

from analysis.evidence import EvidenceBundle, FrozenModel, Identifier, Role, ROLES

_MAX_MODEL_BYTES = 24 * 1024
_REPORT_TEXT = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]
_ACTION = re.compile(
    r"\b(?:buy|sell|invest in|accumulate (?:the )?shares|short this|go long|go short|"
    r"place (?:an? )?order|"
    r"long position|short position|"
    r"stop[\s-]*loss|take[\s-]*profit|price target|target price|SL|TP|"
    r"kup|kupuj|kupić|kupno|kupna|sprzedaj|sprzedawać|sprzedać|sprzedaży|sprzedaż|"
    r"otwórz pozycję|zamknij pozycję|zajmij (?:długą|krótką) pozycję|"
    r"cena docelowa|złóż zlecenie)\b",
    re.IGNORECASE,
)


class InvalidReport(ValueError):
    """Validation failure that is safe to show in a job step and never contains model text."""

    def __init__(self) -> None:
        super().__init__("LLM_OUTPUT_INVALID")


def _safe_text(value: str) -> str:
    normalized = unicodedata.normalize("NFKC", value)
    if _ACTION.search(normalized) or any(
        unicodedata.category(char).startswith("C") for char in normalized
    ):
        raise ValueError("disallowed report content")
    return value


class Finding(FrozenModel):
    text: _REPORT_TEXT
    evidence_refs: tuple[Identifier, ...] = Field(min_length=1, max_length=12)

    @field_validator("text")
    @classmethod
    def validate_text(cls, value: str) -> str:
        return _safe_text(value)

    @field_validator("evidence_refs")
    @classmethod
    def unique_refs(cls, refs: tuple[str, ...]) -> tuple[str, ...]:
        if len(set(refs)) != len(refs):
            raise ValueError("duplicate evidence reference")
        return refs


class AgentReport(FrozenModel):
    schema_version: Literal["1"]
    role: Role
    summary: _REPORT_TEXT
    trend: Literal["UP", "DOWN", "SIDEWAYS", "UNKNOWN"] = "UNKNOWN"
    observations: tuple[Finding, ...] = Field(default=(), max_length=12)
    strengths: tuple[Finding, ...] = Field(default=(), max_length=8)
    weaknesses: tuple[Finding, ...] = Field(default=(), max_length=8)
    risks: tuple[Finding, ...] = Field(default=(), max_length=8)
    missing_data: tuple[Identifier, ...] = Field(default=(), max_length=18)

    @field_validator("summary")
    @classmethod
    def validate_summary(cls, value: str) -> str:
        return _safe_text(value)

    @property
    def refs(self) -> set[str]:
        return {
            ref
            for finding in self.observations + self.strengths + self.weaknesses + self.risks
            for ref in finding.evidence_refs
        }


class FinalReport(FrozenModel):
    schema_version: Literal["1"] = "1"
    scope: Literal["FULL", "EXPLICIT_SUBSET"]
    selected_roles: tuple[Role, ...] = Field(min_length=1, max_length=3)
    agent_results: tuple[AgentReport, ...] = Field(min_length=1, max_length=3)
    evidence_refs: tuple[Identifier, ...]
    limitations: tuple[str, ...]


def selected_roles(roles: tuple[Role, ...]) -> tuple[Role, ...]:
    selected = tuple(role for role in ROLES if role in roles)
    if not selected or len(selected) != len(roles):
        raise ValueError("select distinct allowed analysis roles")
    if "synthesis" in selected and len(selected) != len(ROLES):
        raise ValueError("synthesis requires both upstream analysis roles")
    return selected


def report_reference_sets(evidence: EvidenceBundle, role: Role) -> tuple[set[str], set[str]]:
    """Return exactly the citation IDs and missing-data IDs accepted for a report."""
    allowed = evidence.evidence_refs
    if role == "technical":
        allowed = {ref for ref in allowed if ref.startswith("technical:")}
    elif role == "fundamental":
        allowed = {ref for ref in allowed if ref.startswith(("fundamental:", "quote:"))}
    missing = {limitation.rsplit(":", 1)[0] for limitation in evidence.limitations}
    return allowed, missing


def _validate_references(report: AgentReport, *, role: Role, evidence: EvidenceBundle) -> None:
    allowed, missing = report_reference_sets(evidence, role)
    if (
        report.role != role
        or not report.refs <= allowed
        or not set(report.missing_data) <= missing
        or (report.trend != "UNKNOWN" and not report.refs)
    ):
        raise InvalidReport


def validate_agent_result(raw: str, *, role: Role, evidence: EvidenceBundle) -> AgentReport:
    """Reject malformed/unavailable/role-invalid evidence before storing any model result."""
    if len(raw) > _MAX_MODEL_BYTES or len(raw.encode("utf-8", errors="replace")) > _MAX_MODEL_BYTES:
        raise InvalidReport
    try:
        report = AgentReport.model_validate_json(raw)
    except ValidationError:
        raise InvalidReport from None
    _validate_references(report, role=role, evidence=evidence)
    return report


def build_final_report(
    evidence: EvidenceBundle, *, roles: tuple[Role, ...], reports: Mapping[Role, AgentReport]
) -> FinalReport:
    ordered = selected_roles(roles)
    if set(ordered) != set(reports):
        raise InvalidReport
    for role, report in reports.items():
        _validate_references(report, role=role, evidence=evidence)
    return FinalReport(
        scope="FULL" if ordered == ROLES else "EXPLICIT_SUBSET",
        selected_roles=ordered,
        agent_results=tuple(reports[role] for role in ordered),
        evidence_refs=tuple(sorted({ref for report in reports.values() for ref in report.refs})),
        limitations=evidence.limitations,
    )
