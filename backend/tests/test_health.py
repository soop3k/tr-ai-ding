import os

import pytest

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret")
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("DJANGO_TESTING", "true")

import django
from django.conf import settings
from django.test import Client

from config import settings as config_settings

django.setup()


@pytest.fixture
def client():
    return Client()


def test_liveness_is_available_without_database_readiness(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_default_allowed_hosts_are_local_only():
    assert "*" not in settings.ALLOWED_HOSTS
    assert {"localhost", "127.0.0.1", "[::1]"}.issubset(settings.ALLOWED_HOSTS)


def test_database_configuration_requires_database_url(monkeypatch):
    monkeypatch.delenv("DATABASE_URL")

    with pytest.raises(RuntimeError, match="DATABASE_URL must be configured"):
        config_settings._database_config()


def test_database_configuration_rejects_sqlite_outside_tests(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.delenv("DJANGO_TESTING")

    with pytest.raises(RuntimeError, match="SQLite is only supported for tests"):
        config_settings._database_config()


def test_database_configuration_allows_explicit_test_sqlite(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("DJANGO_TESTING", "true")

    assert config_settings._database_config() == {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }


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
