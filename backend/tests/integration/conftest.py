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
    os.environ.setdefault("TESTCONTAINERS_HOST_OVERRIDE", "127.0.0.1")
    with (
        PostgresContainer("postgres:16.6-alpine") as postgres,
        KafkaContainer("confluentinc/cp-kafka:7.6.0").with_kraft() as kafka,
    ):
        database_url = postgres.get_connection_url(driver=None)
        parsed = urlparse(database_url)
        username = unquote(parsed.username or "")
        password = unquote(parsed.password or "")
        host = parsed.hostname or "127.0.0.1"
        port = str(parsed.port or 5432)
        name = parsed.path.removeprefix("/")
        database = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": name,
            "USER": username,
            "PASSWORD": password,
            "HOST": host,
            "PORT": port,
            "OPTIONS": {},
            "TIME_ZONE": "UTC",
            "CONN_MAX_AGE": 0,
            "CONN_HEALTH_CHECKS": False,
            "AUTOCOMMIT": True,
            "ATOMIC_REQUESTS": False,
        }
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("DATABASE_URL", database_url)
            settings.DATABASES["default"] = database
            connections.databases["default"] = database
            connections.close_all()
            try:
                del connections._connections.default
            except AttributeError:
                pass
            with django_db_blocker.unblock():
                call_command("migrate", verbosity=0, interactive=False)
            yield {"kafka": kafka.get_bootstrap_server()}
            connections.close_all()


@pytest.fixture(autouse=True)
def clean_database(django_db_blocker: Any) -> Iterator[None]:
    with django_db_blocker.unblock():
        call_command("flush", verbosity=0, interactive=False)
        yield
