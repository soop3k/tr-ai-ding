"""POC01 resource cleanup for per-test PostgreSQL probe schemas."""

from __future__ import annotations

import pytest

from tests.poc01.probes import ProbeDatabase

@pytest.fixture(autouse=True)
def cleanup_probe_schemas() -> None:
    yield
    for database in list(ProbeDatabase._instances):
        database.close()
