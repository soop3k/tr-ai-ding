"""Deterministic, Python-only CrewAI Flow used by the P04.2 proof."""

from __future__ import annotations

import asyncio
import hashlib
import re
import time
from collections.abc import Mapping, MutableMapping
from dataclasses import asdict, dataclass
from typing import Any, ClassVar, Literal

try:
    from pydantic import BaseModel
except ImportError:  # pragma: no cover - only used by dependency-free local checks
    class BaseModel:
        """Small compatibility seam for importing the contract without Pydantic."""

        def __init__(self, **values: Any) -> None:
            for name, value in values.items():
                setattr(self, name, value)

        def model_dump(self) -> dict[str, Any]:
            """Return the state as a plain serializable mapping."""
            return self.__dict__.copy()

try:
    from crewai.flow.flow import Flow, start
except ImportError:  # pragma: no cover - only used by dependency-free local checks
    class Flow:
        """Small compatibility seam for running the contract without CrewAI."""

        def __init__(
            self,
            state: Any = None,
            *,
            initial_state: Any = None,
            **_: Any,
        ) -> None:
            self._state = state if initial_state is None else initial_state

        @classmethod
        def __class_getitem__(cls, _state_type: Any) -> type["Flow"]:
            """Accept the same generic spelling as CrewAI's Flow base."""
            return cls

        def kickoff(self) -> Any:
            """Run the method marked with the local ``start`` decorator."""
            for name in dir(self):
                candidate = getattr(self, name)
                if getattr(candidate, "_poc04_start", False):
                    return candidate()
            raise RuntimeError("Flow has no start step")

        @property
        def state(self) -> Any:
            """Return the state supplied to the compatibility Flow."""
            return self._state

    def start() -> Any:
        """Mark a method as the fallback Flow start step."""
        def decorator(function: Any) -> Any:
            function._poc04_start = True
            return function

        return decorator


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
    """Keep only a W3C trace ID, replacing malformed values."""
    return value if re.fullmatch(r"[0-9a-f]{32}", value) else "invalid"


def _safe_correlation_id(value: str) -> str:
    """Keep bounded correlation identifiers without control characters."""
    if re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", value):
        return value
    return "invalid"


class _DiagnosticState(BaseModel):
    """Input state carried by the Flow's single Python step."""

    command: str
    delay_seconds: float
    trace_id: str
    correlation_id: str
    outcome: dict[str, Any] | None = None


def _extract_outcome(source: Any) -> FlowOutcome | None:
    """Read an outcome from a Flow output or object/mapping state."""
    if isinstance(source, FlowOutcome):
        return source
    if isinstance(source, Mapping):
        raw_outcome = source.get("outcome")
    else:
        raw_outcome = getattr(source, "outcome", None)
    if isinstance(raw_outcome, FlowOutcome):
        return raw_outcome
    if isinstance(raw_outcome, Mapping):
        return FlowOutcome(**raw_outcome)
    return None


def _store_outcome(state: Any, outcome: FlowOutcome) -> None:
    """Store a serializable outcome on object or mapping state."""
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
        """Compute the approved checksum or return a controlled failure."""
        state = self.state
        if state.delay_seconds > 0:
            time.sleep(state.delay_seconds)

        base = {
            "step": self.step_name,
            "trace_id": state.trace_id,
            "correlation_id": state.correlation_id,
        }
        if state.command == "DIAGNOSTIC_SIMULATED_FAILURE":
            outcome = FlowOutcome(
                status="FAILED",
                error_code="FLOW_STEP_FAILED",
                evidence={**base, "status": "FAILED", "error_code": "FLOW_STEP_FAILED"},
                **base,
            )
        elif state.command != "DIAGNOSTIC":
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
    """Construct and synchronously execute one Flow instance."""
    flow = DiagnosticFlow(state)
    kickoff_output = flow.kickoff()
    outcome = _extract_outcome(kickoff_output)
    if outcome is not None:
        return outcome
    try:
        flow_state = flow.state
    except Exception as exc:
        raise RuntimeError("diagnostic Flow completed without a terminal outcome") from exc
    outcome = _extract_outcome(flow_state)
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
    """Execute a bounded diagnostic Flow without blocking the event loop."""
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
    try:
        # The timeout probe must be cancellable by the event loop.  Keeping
        # this simulated delay async also prevents asyncio.run() from waiting
        # for a worker thread after wait_for has classified the terminal state.
        if command == "DIAGNOSTIC_SIMULATED_TIMEOUT":
            await asyncio.wait_for(asyncio.sleep(delay_seconds), timeout=timeout_seconds)
            return await asyncio.to_thread(_kickoff, state)
        return await asyncio.wait_for(
            asyncio.to_thread(_kickoff, state), timeout=timeout_seconds
        )
    except asyncio.TimeoutError:
        evidence = {
            "step": DiagnosticFlow.step_name,
            "status": "TIMED_OUT",
            "error_code": "FLOW_STEP_TIMEOUT",
            "trace_id": safe_trace_id,
            "correlation_id": safe_correlation_id,
        }
        return FlowOutcome(
            status="TIMED_OUT",
            step=DiagnosticFlow.step_name,
            trace_id=safe_trace_id,
            correlation_id=safe_correlation_id,
            error_code="FLOW_STEP_TIMEOUT",
            evidence=evidence,
        )
    except Exception:
        evidence = {
            "step": DiagnosticFlow.step_name,
            "status": "FAILED",
            "error_code": "FLOW_STEP_FAILED",
            "trace_id": safe_trace_id,
            "correlation_id": safe_correlation_id,
        }
        return FlowOutcome(
            status="FAILED",
            step=DiagnosticFlow.step_name,
            trace_id=safe_trace_id,
            correlation_id=safe_correlation_id,
            error_code="FLOW_STEP_FAILED",
            evidence=evidence,
        )


run_diagnostic = execute_diagnostic
