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
        pytest.fail(
            "BLOCKED: POC01 requires a reachable real PostgreSQL instance; "
            f"connection to {_redacted_database_url(database_url)!r} failed with "
            f"{type(error).__name__}: {error}"
        )
