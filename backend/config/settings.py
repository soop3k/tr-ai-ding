import os
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.getenv("DJANGO_DEBUG", "false").lower() == "true"
TEST_MODE = os.getenv("DJANGO_TESTING", "false").lower() == "true"
_development_secret = "foundation-development-key"
_secret_key = os.getenv("DJANGO_SECRET_KEY", "").strip()
_known_placeholders = {
    "change-me-local-only",
    "development-secret",
    "django-insecure-change-me",
    "foundation-development-key",
    "test-only-secret",
}
if not _secret_key:
    if not (DEBUG or TEST_MODE):
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set outside DEBUG/test mode")
    _secret_key = _development_secret
elif _secret_key.lower() in _known_placeholders and not (DEBUG or TEST_MODE):
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must not use a development placeholder")
SECRET_KEY = _secret_key
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]
ROOT_URLCONF = "config.urls"
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "telemetry.middleware.OpenTelemetryMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "jobs",
]
TEMPLATES: list[dict[str, object]] = []
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_URL = os.getenv("DATABASE_URL", "")
DATABASES: dict[str, dict[str, object]]
if DATABASE_URL.startswith(("postgres://", "postgresql://")):
    database_url = urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": database_url.path.removeprefix("/"),
            "USER": database_url.username or "",
            "PASSWORD": database_url.password or "",
            "HOST": database_url.hostname or "",
            "PORT": str(database_url.port or 5432),
        }
    }
else:
    DATABASES = {
        "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}
    }

USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
APP_VERSION = os.getenv("APP_VERSION", "0.1.0")
try:
    HEALTH_DATABASE_CONNECT_TIMEOUT = int(os.getenv("HEALTH_DATABASE_CONNECT_TIMEOUT", "1"))
except ValueError as exc:
    raise ImproperlyConfigured(
        "HEALTH_DATABASE_CONNECT_TIMEOUT must be a positive integer"
    ) from exc
if HEALTH_DATABASE_CONNECT_TIMEOUT < 1:
    raise ImproperlyConfigured("HEALTH_DATABASE_CONNECT_TIMEOUT must be a positive integer")
try:
    HEALTH_PROCESS_HEARTBEAT_MAX_AGE = int(os.getenv("HEALTH_PROCESS_HEARTBEAT_MAX_AGE", "15"))
except ValueError as exc:
    raise ImproperlyConfigured(
        "HEALTH_PROCESS_HEARTBEAT_MAX_AGE must be a positive integer"
    ) from exc
if HEALTH_PROCESS_HEARTBEAT_MAX_AGE < 1:
    raise ImproperlyConfigured("HEALTH_PROCESS_HEARTBEAT_MAX_AGE must be a positive integer")
try:
    HEALTH_PROCESS_HEARTBEAT_INTERVAL = float(os.getenv("HEALTH_PROCESS_HEARTBEAT_INTERVAL", "5"))
except ValueError as exc:
    raise ImproperlyConfigured(
        "HEALTH_PROCESS_HEARTBEAT_INTERVAL must be a positive number"
    ) from exc
if HEALTH_PROCESS_HEARTBEAT_INTERVAL <= 0:
    raise ImproperlyConfigured("HEALTH_PROCESS_HEARTBEAT_INTERVAL must be a positive number")
if HEALTH_PROCESS_HEARTBEAT_INTERVAL >= HEALTH_PROCESS_HEARTBEAT_MAX_AGE:
    raise ImproperlyConfigured(
        "HEALTH_PROCESS_HEARTBEAT_INTERVAL must be shorter than " "HEALTH_PROCESS_HEARTBEAT_MAX_AGE"
    )
