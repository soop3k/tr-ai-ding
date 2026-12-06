"""Verify the installed stack and create a disposable schema in real PostgreSQL."""

import os
import platform
from importlib.metadata import version

import django
from django.conf import settings
from django.db import connection, transaction
from poc02_harness import check_runtime, new_namespace
from psycopg import sql


def test_django_uses_an_isolated_postgresql_schema() -> None:
    runtime = check_runtime(os.environ)
    schema = new_namespace().schema
    settings.configure(
        DATABASES={
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "HOST": "postgres",
                "PORT": "5432",
                "NAME": "poc02",
                "USER": "poc02",
                "PASSWORD": runtime.database_password,
                "OPTIONS": {"connect_timeout": 5, "options": "-c statement_timeout=5000"},
            },
        },
    )
    django.setup()
    try:
        # Roll back the namespace after verifying it on the real server.
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
            cursor.execute(sql.SQL("SET LOCAL search_path TO {}").format(sql.Identifier(schema)))
            cursor.execute("SELECT current_schema(), current_setting('server_version')")
            actual_schema, postgres_version = cursor.fetchone()
            assert actual_schema == schema
            assert postgres_version == "16.6", (
                "Expected PostgreSQL server version exactly 16.6, "
                f"got {postgres_version!r}"
            )
            print(f"Python {platform.python_version()}, PostgreSQL {postgres_version}")
            for package in ("FastStream", "aiokafka", "Django", "psycopg", "psycopg-binary"):
                print(f"{package} {version(package)}")
            transaction.set_rollback(True)
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_namespace WHERE nspname = %s", (schema,))
            assert cursor.fetchone() is None
    finally:
        connection.close()
