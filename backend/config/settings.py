import os
from pathlib import Path
from urllib.parse import urlparse

BASE_DIR = Path(__file__).resolve().parent.parent


def _required_secret_key() -> str:
    value = os.environ.get("DJANGO_SECRET_KEY", "").strip()
    if not value:
        raise RuntimeError("DJANGO_SECRET_KEY must be configured")
    return value


def _database_config() -> dict:
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("DATABASE_URL must be configured")

    parsed = urlparse(database_url)
    if parsed.scheme == "sqlite":
        if os.environ.get("DJANGO_TESTING", "").lower() != "true":
            raise RuntimeError("SQLite is only supported for tests")
        database_name = parsed.path[1:] if parsed.path.startswith("//") else parsed.path.lstrip("/")
        if not database_name:
            raise RuntimeError("DATABASE_URL must include a SQLite database path")
        name = (
            database_name
            if database_name == ":memory:" or database_name.startswith("/")
            else str(BASE_DIR / database_name)
        )
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": name}
    if parsed.scheme in {"postgres", "postgresql"}:
        if not parsed.hostname or not parsed.path.lstrip("/"):
            raise RuntimeError("DATABASE_URL must include PostgreSQL host and database")
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/"),
            "USER": parsed.username or "",
            "PASSWORD": parsed.password or "",
            "HOST": parsed.hostname,
            "PORT": str(parsed.port or 5432),
        }
    raise RuntimeError("DATABASE_URL must use PostgreSQL")


SECRET_KEY = _required_secret_key()
DEBUG = os.environ.get("DJANGO_DEBUG", "false").lower() == "true"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

INSTALLED_APPS = []
MIDDLEWARE = []
TEMPLATES = []

DATABASES = {"default": _database_config()}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
