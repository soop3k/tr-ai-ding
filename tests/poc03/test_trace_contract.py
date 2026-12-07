"""TDD contract tests for the POC03 trace propagation probe."""

from __future__ import annotations

import json

import pytest

from poc03_harness import check_runtime
from telemetry.propagation import (
    CORRELATION_HEADER,
    TRACEPARENT_HEADER,
    diagnostics,
    extract_context,
    inject_context,
)
from run import safe_output


def test_valid_w3c_context_round_trips_through_outbox_headers() -> None:
    """The durable header seam preserves trace and correlation identity."""
    headers: dict[str, str] = {}
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    correlation_id = "corr-poc03-001"

    inject_context(headers, traceparent=traceparent, correlation_id=correlation_id)

    assert headers == {TRACEPARENT_HEADER: traceparent, CORRELATION_HEADER: correlation_id}
    assert extract_context(headers) == (traceparent, correlation_id)


def test_unsampled_w3c_context_round_trips_through_outbox_headers() -> None:
    """The valid W3C trace-parent flags 00 are preserved as unsampled context."""
    headers: dict[str, str] = {}
    traceparent = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-00"

    inject_context(headers, traceparent=traceparent, correlation_id="corr-poc03-002")

    assert extract_context(headers)[0] == traceparent


@pytest.mark.parametrize("headers", [{}, {TRACEPARENT_HEADER: "not-a-trace"}, {CORRELATION_HEADER: "secret\n"}])
def test_malformed_headers_are_not_trusted(headers: dict[str, str]) -> None:
    """Missing and malformed message headers cannot create trusted context."""
    assert extract_context(headers) == (None, None)


def test_diagnostics_keep_ids_but_not_payload_or_credentials() -> None:
    """Diagnostics expose correlation only, never arbitrary values or credentials."""
    rendered = diagnostics(
        trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
        correlation_id="corr-poc03-001",
        payload={"password": "do-not-log", "strategy": "private"},
    )
    parsed = json.loads(rendered)
    assert parsed["trace_id"] == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert parsed["correlation_id"] == "corr-poc03-001"
    assert parsed["payload"] == {"present": True}
    assert "do-not-log" not in rendered
    assert "private" not in rendered


def test_diagnostics_discard_attacker_controlled_metadata() -> None:
    """Payload keys and values never become diagnostic output."""
    rendered = diagnostics(
        trace_id="attacker-trace",
        correlation_id="attacker\ncorrelation",
        payload={"attacker-key": "attacker-value"},
    )

    assert json.loads(rendered) == {
        "correlation_id": "invalid",
        "payload": {"present": True},
        "trace_id": "invalid",
    }


def test_runtime_repr_redacts_database_secret_and_endpoints_are_allowlisted() -> None:
    """Runtime configuration does not expose secrets or accept arbitrary telemetry hosts."""
    runtime = check_runtime(
        {
            "POC03_DATABASE_URL": "postgresql://poc03:secret@postgres:5432/poc03",
            "POC03_KAFKA_BOOTSTRAP_SERVERS": "kafka:9092",
        }
    )

    assert "secret" not in repr(runtime)
    with pytest.raises(RuntimeError, match="telemetry endpoints"):
        check_runtime(
            {
                "POC03_DATABASE_URL": "postgresql://poc03:secret@postgres:5432/poc03",
                "POC03_KAFKA_BOOTSTRAP_SERVERS": "kafka:9092",
                "POC03_JAEGER_QUERY": "http://attacker.invalid:16686",
            }
        )


def test_runner_output_redacts_credentials_and_bounds_diagnostics() -> None:
    secret = "generated-secret"
    rendered = safe_output(
        f"postgresql://poc03:{secret}@postgres:5432/poc03 {secret} " + "x" * 5000,
        secret,
    )
    assert secret not in rendered
    assert "[redacted]" in rendered
    assert len(rendered) <= 4000
