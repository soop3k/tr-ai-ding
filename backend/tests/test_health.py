import os

import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")

import django
from django.test import Client

django.setup()


@pytest.fixture
def client():
    return Client()


def test_liveness_is_available_without_database_readiness(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_is_available_after_migrations_succeed(client, monkeypatch):
    monkeypatch.setattr("config.health.database_is_ready", lambda: True)
    monkeypatch.setattr("config.health.migrations_are_applied", lambda: True)

    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_is_unavailable_when_migrations_fail(client, monkeypatch):
    monkeypatch.setattr("config.health.database_is_ready", lambda: True)
    monkeypatch.setattr("config.health.migrations_are_applied", lambda: False)

    response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "reason": "migrations_pending"}


def test_startup_migration_failure_is_not_swallowed(monkeypatch):
    from config import startup

    def fail_migration(*args, **kwargs):
        raise RuntimeError("migration failed")

    monkeypatch.setattr(startup, "call_command", fail_migration)

    with pytest.raises(RuntimeError, match="migration failed"):
        startup.run_migrations()
