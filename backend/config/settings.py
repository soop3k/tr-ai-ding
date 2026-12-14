import os
import re
from pathlib import Path
from urllib.parse import urlparse

from django.core.exceptions import ImproperlyConfigured

from llm.configuration import RouterConfigurationError, load_config

BASE_DIR = Path(__file__).resolve().parent.parent
# Price and provider destinations are controlled by our adapter, not by a
# framework-side remote model catalog. Set before any CrewAI/LiteLLM import.
os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
try:
    LLM_ROUTER_CONFIG = load_config()
except RouterConfigurationError as exc:
    raise ImproperlyConfigured("Invalid LLM routing configuration") from exc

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
# Middleware rejections must use the same Problem Details contract as REST views.
CSRF_FAILURE_VIEW = "jobs.presentation.csrf_failure"
SESSION_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SAMESITE = "Lax"
SECURE_CONTENT_TYPE_NOSNIFF = True
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]").split(",")
    if host.strip()
]
ROOT_URLCONF = "config.urls"
JOB_DOMAIN_LANES_ENABLED = os.getenv("JOB_DOMAIN_LANES_ENABLED", "false").lower() == "true"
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
    "market_data",
    "technical_analysis",
    "llm.apps.LlmConfig",
    "analysis.apps.AnalysisConfig",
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


def _bounded_limit(name: str, default: int, maximum: int) -> int:
    raw = os.getenv(name, str(default))
    try:
        value = int(raw)
    except ValueError:
        raise ImproperlyConfigured(f"{name} must be a positive, bounded integer") from None
    if not 1 <= value <= maximum:
        raise ImproperlyConfigured(f"{name} must be between 1 and {maximum}")
    return value


JOB_LANE_LIMITS_ENABLED = os.getenv("JOB_LANE_LIMITS_ENABLED", "false").lower() == "true"
JOB_IMPORT_CONCURRENCY = _bounded_limit("JOB_IMPORT_CONCURRENCY", 2, 4)
JOB_PYTHON_CONCURRENCY = _bounded_limit("JOB_PYTHON_CONCURRENCY", 2, 4)
JOB_LLM_CONCURRENCY = _bounded_limit("JOB_LLM_CONCURRENCY", 1, 4)
MARKET_DATA_SHARED_LIMITS = os.getenv("MARKET_DATA_SHARED_LIMITS", "false").lower() == "true"
ALPACA_REQUESTS_PER_MINUTE = _bounded_limit("ALPACA_REQUESTS_PER_MINUTE", 30, 1000)
ALPACA_REQUEST_CONCURRENCY = _bounded_limit("ALPACA_REQUEST_CONCURRENCY", 2, 16)
TWELVE_DATA_REQUESTS_PER_MINUTE = _bounded_limit("TWELVE_DATA_REQUESTS_PER_MINUTE", 4, 1000)
TWELVE_DATA_REQUEST_CONCURRENCY = _bounded_limit("TWELVE_DATA_REQUEST_CONCURRENCY", 1, 16)
if (JOB_LANE_LIMITS_ENABLED or MARKET_DATA_SHARED_LIMITS) and DATABASES["default"][
    "ENGINE"
] != "django.db.backends.postgresql":
    raise ImproperlyConfigured("Shared execution limits require PostgreSQL")


USE_TZ = True
TIME_ZONE = "UTC"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
APP_VERSION = os.getenv("APP_VERSION", "0.1.0")

# Market-data credentials are deliberately read only from the environment.  The
# presentation layer uses these booleans to describe configuration state; it
# never receives or serializes the credential values themselves.
MARKET_DATA_PROVIDER_CHOICES = ("ALPACA", "TWELVE_DATA")
MARKET_DATA_PRIMARY_PROVIDER = os.getenv("MARKET_DATA_PRIMARY_PROVIDER", "ALPACA").strip().upper()
if MARKET_DATA_PRIMARY_PROVIDER not in MARKET_DATA_PROVIDER_CHOICES:
    raise ImproperlyConfigured(
        "MARKET_DATA_PRIMARY_PROVIDER must be one of: " + ", ".join(MARKET_DATA_PROVIDER_CHOICES)
    )
MARKET_DATA_ALPACA_API_KEY = os.getenv("APCA_API_KEY_ID", os.getenv("ALPACA_API_KEY", "")).strip()
MARKET_DATA_ALPACA_API_SECRET = os.getenv(
    "APCA_API_SECRET_KEY", os.getenv("ALPACA_API_SECRET", "")
).strip()
MARKET_DATA_ALPACA_FEED = os.getenv("ALPACA_DATA_FEED", "iex").strip().lower()
MARKET_DATA_ALPACA_LISTINGS = os.getenv("ALPACA_LISTINGS", "[]")
# This is the requested series only. SIP is not advertised or routed until a
# recent successful SIP source test validates the account's data entitlement.
if MARKET_DATA_ALPACA_FEED not in {"iex", "sip"}:
    raise ImproperlyConfigured("ALPACA_DATA_FEED must be one of: iex, sip")
MARKET_DATA_TWELVE_DATA_API_KEY = (
    os.getenv("MARKET_TWELVE_DATA_API_KEY", "").strip()
    or os.getenv("TWELVE_DATA_API_KEY", "").strip()
)
MARKET_DATA_SOURCE_PROBES = {
    "ALPACA": os.getenv("ALPACA_SOURCE_PROBE", ""),
    "TWELVE_DATA": os.getenv("TWELVE_DATA_SOURCE_PROBE", ""),
}
if MARKET_DATA_TWELVE_DATA_API_KEY and not re.fullmatch(
    r"[A-Za-z0-9_-]{1,256}", MARKET_DATA_TWELVE_DATA_API_KEY
):
    raise ImproperlyConfigured("The Twelve Data API key has an invalid format")


def _market_data_provider_configured(provider: str) -> bool:
    if provider == "ALPACA":
        return bool(MARKET_DATA_ALPACA_API_KEY and MARKET_DATA_ALPACA_API_SECRET)
    if provider == "TWELVE_DATA":
        return bool(MARKET_DATA_TWELVE_DATA_API_KEY)
    return False


MARKET_DATA_PROVIDER_CONFIGURED = {
    provider: _market_data_provider_configured(provider)
    for provider in MARKET_DATA_PROVIDER_CHOICES
}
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
