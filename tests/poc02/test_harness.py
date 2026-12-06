"""Protect the isolation and diagnostic boundaries of the POC02 harness."""

import re
from collections.abc import Mapping

import pytest
from poc02_harness import check_runtime, new_namespace, safe_output


def test_namespace_names_are_valid_and_unique() -> None:
    first = new_namespace()
    second = new_namespace()
    assert first != second
    assert re.fullmatch(r"poc02[a-f0-9]{32}", first.project)
    assert re.fullmatch(r"poc02[a-f0-9]{32}_schema", first.schema)
    assert first.topic == f"{first.project}-topic"
    assert first.group == f"{first.project}-group"


@pytest.mark.parametrize(
    "environment",
    [
        {},
        {
            "POC02_KAFKA_BOOTSTRAP_SERVERS": "shared-kafka:9092",
            "POC02_DATABASE_URL": "postgresql://poc02:private-value@postgres:5432/poc02",
        },
        {
            "POC02_KAFKA_BOOTSTRAP_SERVERS": "kafka:9092",
            "POC02_DATABASE_URL": "postgresql://poc02:private-value@shared-pg:5432/poc02",
        },
        {
            "POC02_KAFKA_BOOTSTRAP_SERVERS": "kafka:9092",
            "POC02_DATABASE_URL": "postgresql://poc02:private-value@postgres:5432/poc02"
            "?host=shared-pg",
        },
    ],
)
def test_invalid_endpoints_fail_without_exposing_credentials(
    environment: Mapping[str, str],
) -> None:
    with pytest.raises(RuntimeError, match="Use the isolated POC02 runner") as failure:
        check_runtime(environment)
    assert "private-value" not in str(failure.value)
    assert failure.value.__cause__ is None


def test_isolated_endpoints_are_accepted() -> None:
    runtime = check_runtime(
        {
            "POC02_KAFKA_BOOTSTRAP_SERVERS": "kafka:9092",
            "POC02_DATABASE_URL": "postgresql://poc02:private-value@postgres:5432/poc02",
        }
    )
    assert runtime.bootstrap_servers == "kafka:9092"
    assert "private-value" not in repr(runtime)


def test_command_diagnostics_redact_secrets_and_limit_output() -> None:
    output = "failed postgresql://poc02:private-value@postgres/" + ("x" * 8000)
    rendered = safe_output(output, "private-value")
    assert "private-value" not in rendered
    assert "[redacted]" in rendered
    assert len(rendered) <= 4000
