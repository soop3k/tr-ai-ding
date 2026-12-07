"""POC01 environment gates for the real PostgreSQL compatibility probe."""

from __future__ import annotations

import os

import psycopg
import pytest

from tests.poc01.harness import DEFAULT_DATABASE_URL


def _redacted_database_url(database_url: str) -> str:
    parsed = psycopg.conninfo.conninfo_to_dict(database_url)
    user = parsed.get("user") or "?"
    host = parsed.get("host") or "?"
    port = parsed.get("port") or "?"
    dbname = parsed.get("dbname") or "?"
    return f"postgresql://{user}:***@{host}:{port}/{dbname}"


def _connection_failure_message(database_url: str, error: psycopg.Error) -> str:
    return (
        "BLOCKED: POC01 requires a reachable real PostgreSQL instance; "
        f"connection to {_redacted_database_url(database_url)!r} failed with "
        f"{type(error).__name__}: {error}"
    )


def test_connection_failure_message_redacts_password() -> None:
    """Connection diagnostics must not expose the database password."""
    database_url = "postgresql://alice:supersecret@127.0.0.1:15432/traiding"
    error = psycopg.OperationalError("connection refused")

    message = _connection_failure_message(database_url, error)

    assert "supersecret" not in message
    assert "postgresql://alice:***@127.0.0.1:15432/traiding" in message


def test_postgresql_is_available_for_poc01() -> None:
    """Require a reachable PostgreSQL instance before running compatibility probes."""
    database_url = os.environ.get(
        "POC01_DATABASE_URL",
        DEFAULT_DATABASE_URL,
    )

    try:
        with psycopg.connect(database_url, connect_timeout=2):
            pass
    except psycopg.Error as error:
        pytest.fail(_connection_failure_message(database_url, error), pytrace=False)
