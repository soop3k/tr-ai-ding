from __future__ import annotations

import os
from collections.abc import Iterator
from typing import Any
from urllib.parse import unquote, urlparse

import pytest
from django.conf import settings
from django.core.management import call_command
from django.db import connections
from testcontainers.kafka import KafkaContainer
from testcontainers.postgres import PostgresContainer


@pytest.fixture(scope="session", autouse=True)
def infrastructure(django_db_blocker: Any) -> Iterator[dict[str, str]]:
    """Provide fresh PostgreSQL and Kafka resources for infrastructure tests only."""
    with pytest.MonkeyPatch.context() as patch:
        if "TESTCONTAINERS_HOST_OVERRIDE" not in os.environ:
            patch.setenv("TESTCONTAINERS_HOST_OVERRIDE", "127.0.0.1")
        with (
            PostgresContainer("postgres:16.6-alpine") as postgres,
            KafkaContainer("confluentinc/cp-kafka:7.6.0").with_kraft() as kafka,
        ):
            database_url = postgres.get_connection_url(driver=None)
            parsed = urlparse(database_url)
            database = {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": parsed.path.removeprefix("/"),
                "USER": unquote(parsed.username or ""),
                "PASSWORD": unquote(parsed.password or ""),
                "HOST": parsed.hostname or "127.0.0.1",
                "PORT": str(parsed.port or 5432),
                "OPTIONS": {},
                "TIME_ZONE": "UTC",
                "CONN_MAX_AGE": 0,
                "CONN_HEALTH_CHECKS": False,
                "AUTOCOMMIT": True,
                "ATOMIC_REQUESTS": False,
                # The handler is already normalized; assigning a new config
                # does not make Django populate the TEST defaults again.
                "TEST": connections.databases["default"]["TEST"].copy(),
            }
            patch.setenv("DATABASE_URL", database_url)
            patch.setitem(settings.DATABASES, "default", database)
            patch.setitem(connections.databases, "default", database)
            patch.delattr(connections._connections, "default", raising=False)
            try:
                with django_db_blocker.unblock():
                    call_command("migrate", verbosity=0, interactive=False)
                yield {"kafka": kafka.get_bootstrap_server()}
            finally:
                integration_connection = getattr(connections._connections, "default", None)
                if integration_connection is not None:
                    try:
                        integration_connection.close()
                    finally:
                        del connections._connections.default


@pytest.fixture(autouse=True)
def clean_database(django_db_blocker: Any) -> Iterator[None]:
    with django_db_blocker.unblock():
        call_command("flush", verbosity=0, interactive=False)
        yield
