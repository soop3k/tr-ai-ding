"""Contract tests for the Python-only P04.2 CrewAI Flow seam."""

from __future__ import annotations

import asyncio
import hashlib
import time

from diagnostics.flow import (
    EXPECTED_CHECKSUM,
    DiagnosticFlow,
    Flow,
    FlowOutcome,
    _extract_outcome,
    _DiagnosticState,
    execute_diagnostic,
)


def test_valid_diagnostic_returns_deterministic_checksum_and_step_evidence() -> None:
    """The approved command completes one observable Python step."""
    outcome = asyncio.run(
        execute_diagnostic(
            "DIAGNOSTIC",
            trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
            correlation_id="corr-poc04-001",
        )
    )

    assert isinstance(outcome, FlowOutcome)
    assert outcome.status == "SUCCEEDED"
    assert outcome.check == "SHA256"
    assert outcome.checksum == EXPECTED_CHECKSUM
    assert outcome.checksum == hashlib.sha256(b"traiding-mvp0").hexdigest()
    assert outcome.step == "diagnostic_checksum"
    assert outcome.trace_id == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert outcome.correlation_id == "corr-poc04-001"
    assert outcome.evidence == {
        "step": "diagnostic_checksum",
        "status": "SUCCEEDED",
        "trace_id": outcome.trace_id,
        "correlation_id": outcome.correlation_id,
    }


def test_flow_is_a_crewai_flow_without_llm_or_provider_configuration() -> None:
    """The implementation exposes a real CrewAI Flow with a Python step only."""
    assert issubclass(DiagnosticFlow, Flow)
    assert not hasattr(DiagnosticFlow, "llm")
    assert not hasattr(DiagnosticFlow, "agent")


def test_kickoff_persists_terminal_outcome_in_serializable_flow_state() -> None:
    """Real kickoff leaves the terminal result in CrewAI's serializable state."""
    flow = DiagnosticFlow(
        _DiagnosticState(
            command="DIAGNOSTIC",
            delay_seconds=0.0,
            trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
            correlation_id="corr-poc04-state",
        )
    )

    flow.kickoff()

    assert flow.state.outcome is not None
    assert flow.state.outcome["status"] == "SUCCEEDED"
    assert flow.state.outcome["checksum"] == EXPECTED_CHECKSUM


def test_outcome_extraction_accepts_object_and_mapping_state() -> None:
    """CrewAI state/output shape differences remain compatible."""
    expected = FlowOutcome(
        status="SUCCEEDED",
        step="diagnostic_checksum",
        trace_id="invalid",
        correlation_id="invalid",
    )

    assert _extract_outcome({"outcome": expected.__dict__}) == expected
    assert _extract_outcome(_DiagnosticState(
        command="DIAGNOSTIC",
        delay_seconds=0.0,
        trace_id="invalid",
        correlation_id="invalid",
        outcome=expected.__dict__,
    )) == expected


def test_controlled_failure_is_terminal_and_sanitized() -> None:
    """A simulated failure cannot be represented as a successful effect."""
    outcome = asyncio.run(
        execute_diagnostic(
            "DIAGNOSTIC_SIMULATED_FAILURE",
            trace_id="not-a-trace",
            correlation_id="secret\ncorrelation",
        )
    )

    assert outcome.status == "FAILED"
    assert outcome.error_code == "FLOW_STEP_FAILED"
    assert outcome.checksum is None
    assert outcome.evidence == {
        "step": "diagnostic_checksum",
        "status": "FAILED",
        "error_code": "FLOW_STEP_FAILED",
        "trace_id": "invalid",
        "correlation_id": "invalid",
    }
    assert "secret" not in repr(outcome)


def test_timeout_is_bounded_terminal_and_has_no_success_fields() -> None:
    """A delayed step is bounded and returns a distinct sanitized outcome."""
    started = time.monotonic()
    outcome = asyncio.run(
        execute_diagnostic(
            "DIAGNOSTIC_SIMULATED_TIMEOUT",
            timeout_seconds=0.03,
            delay_seconds=0.20,
        )
    )

    assert time.monotonic() - started < 0.15
    assert outcome.status == "TIMED_OUT"
    assert outcome.error_code == "FLOW_STEP_TIMEOUT"
    assert outcome.checksum is None
    assert outcome.evidence["status"] == "TIMED_OUT"
    assert "checksum" not in outcome.evidence
