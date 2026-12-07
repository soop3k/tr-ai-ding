"""Minimal Django/PostgreSQL harness used by POC01 contract tests."""

from __future__ import annotations

import os
import platform
from dataclasses import dataclass

import django
import psycopg
from django.conf import settings
from django.db import connection
from importlib.metadata import version


DEFAULT_DATABASE_URL = (
    "postgresql://traiding:change-me-local-only@127.0.0.1:15432/traiding"
)


@dataclass(frozen=True)
class RuntimeVersions:
    """Exact runtime versions used by the POC01 harness."""

    python: str
    django: str
    psycopg: str
    postgresql: str
    python_outbox_core: str


def configure_django() -> None:
    """Configure Django once using the real PostgreSQL URL for POC01."""
    if settings.configured:
        return

    database_url = os.environ.get("POC01_DATABASE_URL", DEFAULT_DATABASE_URL)
    database = psycopg.conninfo.conninfo_to_dict(database_url)
    settings.configure(
        DATABASES={
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": database["dbname"],
                "USER": database["user"],
                "PASSWORD": database["password"],
                "HOST": database["host"],
                "PORT": database["port"],
            }
        },
        INSTALLED_APPS=[],
        SECRET_KEY="poc01-only",
        USE_TZ=True,
    )
    django.setup()


def runtime_versions() -> RuntimeVersions:
    """Connect to PostgreSQL and return reproducibility metadata."""
    configure_django()
    with connection.cursor() as cursor:
        cursor.execute("SELECT version()")
        postgres_version = str(cursor.fetchone()[0])

    return RuntimeVersions(
        python=platform.python_version(),
        django=django.get_version(),
        psycopg=psycopg.__version__,
        postgresql=postgres_version,
        python_outbox_core=version("python-outbox-core"),
    )
