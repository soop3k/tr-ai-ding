"""Reusable Python-only diagnostic Flow; requires the real CrewAI runtime."""

from __future__ import annotations

import asyncio
import hashlib
import re
import time
from collections.abc import Mapping, MutableMapping
from dataclasses import asdict, dataclass
from typing import Any, ClassVar, Literal

from opentelemetry import trace
from crewai.flow.flow import Flow, start
from pydantic import BaseModel


INPUT_TEXT = "traiding-mvp0"
EXPECTED_CHECKSUM = hashlib.sha256(INPUT_TEXT.encode("utf-8")).hexdigest()
TerminalStatus = Literal["SUCCEEDED", "FAILED", "TIMED_OUT"]


@dataclass(frozen=True)
class FlowOutcome:
    """Sanitized terminal outcome returned by the diagnostic Flow."""

    status: TerminalStatus
    step: str
    trace_id: str
    correlation_id: str
    check: str | None = None
    checksum: str | None = None
    error_code: str | None = None
    evidence: dict[str, str] | None = None


def _safe_trace_id(value: str) -> str:
    return value if re.fullmatch(r"[0-9a-f]{32}", value) else "invalid"


def _safe_correlation_id(value: str) -> str:
    if re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value):
        return value
    return "invalid"


class _DiagnosticState(BaseModel):
    command: str
    delay_seconds: float
    trace_id: str
    correlation_id: str
    outcome: dict[str, Any] | None = None


def _extract_outcome(source: Any) -> FlowOutcome | None:
    if isinstance(source, FlowOutcome):
        return source
    raw_outcome = (
        source.get("outcome") if isinstance(source, Mapping) else getattr(source, "outcome", None)
    )
    if isinstance(raw_outcome, FlowOutcome):
        return raw_outcome
    if isinstance(raw_outcome, Mapping):
        return FlowOutcome(**raw_outcome)
    return None


def _store_outcome(state: Any, outcome: FlowOutcome) -> None:
    serialized = asdict(outcome)
    if isinstance(state, MutableMapping):
        state["outcome"] = serialized
    else:
        state.outcome = serialized


class DiagnosticFlow(Flow[_DiagnosticState]):
    """CrewAI Flow containing exactly one deterministic Python step."""

    step_name: ClassVar[str] = "diagnostic_checksum"

    def __init__(self, state: _DiagnosticState) -> None:
        super().__init__(initial_state=state)

    @start()
    def diagnostic_checksum(self) -> FlowOutcome:
        state = self.state
        if state.delay_seconds > 0:
            time.sleep(state.delay_seconds)
        base = {
            "step": self.step_name,
            "trace_id": state.trace_id,
            "correlation_id": state.correlation_id,
        }
        if state.command == "DIAGNOSTIC_SIMULATED_FAILURE" or state.command != "DIAGNOSTIC":
            outcome = FlowOutcome(
                status="FAILED",
                error_code="FLOW_STEP_FAILED",
                evidence={**base, "status": "FAILED", "error_code": "FLOW_STEP_FAILED"},
                **base,
            )
        else:
            outcome = FlowOutcome(
                status="SUCCEEDED",
                check="SHA256",
                checksum=EXPECTED_CHECKSUM,
                evidence={**base, "status": "SUCCEEDED"},
                **base,
            )
        _store_outcome(state, outcome)
        return outcome


def _kickoff(state: _DiagnosticState) -> FlowOutcome:
    flow = DiagnosticFlow(state)
    kickoff_output = flow.kickoff()
    outcome = _extract_outcome(kickoff_output)
    if outcome is not None:
        return outcome
    outcome = _extract_outcome(flow.state)
    if outcome is None:
        raise RuntimeError("diagnostic Flow completed without a terminal outcome")
    return outcome


async def execute_diagnostic(
    command: str,
    *,
    trace_id: str = "invalid",
    correlation_id: str = "invalid",
    timeout_seconds: float = 5.0,
    delay_seconds: float = 0.0,
) -> FlowOutcome:
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")
    if delay_seconds < 0:
        raise ValueError("delay_seconds must not be negative")
    safe_trace_id = _safe_trace_id(trace_id)
    safe_correlation_id = _safe_correlation_id(correlation_id)
    state = _DiagnosticState(
        command=command,
        delay_seconds=delay_seconds,
        trace_id=safe_trace_id,
        correlation_id=safe_correlation_id,
    )
    with trace.get_tracer("traiding.flow").start_as_current_span("diagnostic.flow"):
        try:
            if command == "DIAGNOSTIC_SIMULATED_TIMEOUT":
                await asyncio.wait_for(asyncio.sleep(delay_seconds), timeout=timeout_seconds)
                return await asyncio.to_thread(_kickoff, state)
            return await asyncio.wait_for(
                asyncio.to_thread(_kickoff, state), timeout=timeout_seconds
            )
        except asyncio.TimeoutError:
            return FlowOutcome(
                status="TIMED_OUT",
                step=DiagnosticFlow.step_name,
                trace_id=safe_trace_id,
                correlation_id=safe_correlation_id,
                error_code="FLOW_STEP_TIMEOUT",
                evidence={
                    "step": DiagnosticFlow.step_name,
                    "status": "TIMED_OUT",
                    "error_code": "FLOW_STEP_TIMEOUT",
                    "trace_id": safe_trace_id,
                    "correlation_id": safe_correlation_id,
                },
            )
        except Exception:
            return FlowOutcome(
                status="FAILED",
                step=DiagnosticFlow.step_name,
                trace_id=safe_trace_id,
                correlation_id=safe_correlation_id,
                error_code="FLOW_STEP_FAILED",
                evidence={
                    "step": DiagnosticFlow.step_name,
                    "status": "FAILED",
                    "error_code": "FLOW_STEP_FAILED",
                    "trace_id": safe_trace_id,
                    "correlation_id": safe_correlation_id,
                },
            )


run_diagnostic = execute_diagnostic
