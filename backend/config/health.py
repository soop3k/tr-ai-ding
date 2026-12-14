import os
import socket
from urllib.parse import urlparse

from datetime import UTC, datetime

from django.conf import settings
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.http import HttpRequest
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from jobs.models import ProcessHeartbeat


def _checked_at() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def database_is_ready() -> bool:
    """Return whether the configured database accepts a bounded connection."""
    options = connection.settings_dict.setdefault("OPTIONS", {})
    missing = object()
    original_timeout = options.get("connect_timeout", missing)
    options["connect_timeout"] = settings.HEALTH_DATABASE_CONNECT_TIMEOUT
    try:
        connection.close()
        connection.ensure_connection()
        return connection.is_usable()
    except Exception:  # noqa: BLE001 - readiness must fail closed on driver errors
        return False
    finally:
        if original_timeout is missing:
            options.pop("connect_timeout", None)
        else:
            options["connect_timeout"] = original_timeout


def migrations_are_applied() -> bool:
    """Return whether all discovered migrations have been applied."""
    try:
        executor = MigrationExecutor(connection)
        return not executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception:  # noqa: BLE001 - readiness must fail closed on migration errors
        return False


def _socket_target(value: str, default_port: int) -> tuple[str, int] | None:
    candidate = value.strip().split(",", 1)[0]
    if not candidate:
        return None
    parsed = urlparse(f"//{candidate}")
    if not parsed.hostname:
        return None
    try:
        port = parsed.port or default_port
    except ValueError:
        return None
    return parsed.hostname, port


def _tcp_probe(value: str, default_port: int) -> bool:
    target = _socket_target(value, default_port)
    if target is None:
        return False
    try:
        with socket.create_connection(target, timeout=0.25):
            return True
    except OSError:
        return False


def kafka_is_reachable() -> tuple[bool, str | None]:
    bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    reachable = _tcp_probe(bootstrap, 9092)
    return reachable, None if reachable else "broker_unavailable"


def telemetry_is_reachable() -> tuple[bool | None, str | None]:
    endpoint = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "").strip()
    if not endpoint:
        return None, "not_configured"
    if os.getenv("OTEL_SDK_DISABLED", "false").lower() == "true":
        return None, "disabled"
    parsed = urlparse(endpoint)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False, "invalid_endpoint"
    target = f"{parsed.hostname}:{parsed.port or (443 if parsed.scheme == 'https' else 80)}"
    reachable = _tcp_probe(target, 443 if parsed.scheme == "https" else 80)
    return reachable, None if reachable else "exporter_unavailable"


def process_is_healthy(role: str) -> tuple[bool | None, str | None]:
    try:
        heartbeat = ProcessHeartbeat.objects.filter(role=role).values("heartbeat_at").first()
    except Exception:  # noqa: BLE001 - health must fail closed on database errors
        return False, "heartbeat_probe_failed"
    if heartbeat is None:
        return None, "heartbeat_unavailable"
    age = (datetime.now(UTC) - heartbeat["heartbeat_at"]).total_seconds()
    if age > settings.HEALTH_PROCESS_HEARTBEAT_MAX_AGE:
        return False, "heartbeat_stale"
    return True, None


def _component(
    name: str, checked_at: str, state: bool | None, detail: str | None = None
) -> dict[str, str]:
    item = {
        "name": name,
        "status": "UP" if state is True else "DOWN" if state is False else "UNKNOWN",
        "checked_at": checked_at,
    }
    if detail:
        item["detail"] = detail
    return item


def _overall_status(components: list[dict[str, str]]) -> str:
    statuses = {component["status"] for component in components}
    if statuses == {"UP"}:
        return "UP"
    if "DOWN" in statuses:
        return "DEGRADED"
    return "UNKNOWN"


class HealthView(APIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: HttpRequest) -> Response:
        checked_at = _checked_at()
        kafka_state, kafka_detail = kafka_is_reachable()
        telemetry_state, telemetry_detail = telemetry_is_reachable()
        worker_state, worker_detail = process_is_healthy(ProcessHeartbeat.Role.WORKER)
        outbox_state, outbox_detail = process_is_healthy(ProcessHeartbeat.Role.OUTBOX_PUBLISHER)
        database_state = database_is_ready()
        components = [
            _component("api", checked_at, True),
            _component(
                "database",
                checked_at,
                database_state,
                "database_unavailable" if not database_state else None,
            ),
            _component("kafka", checked_at, kafka_state, kafka_detail),
            _component("worker", checked_at, worker_state, worker_detail),
            _component("outbox", checked_at, outbox_state, outbox_detail),
            _component("telemetry", checked_at, telemetry_state, telemetry_detail),
        ]
        if settings.JOB_DOMAIN_LANES_ENABLED:
            for lane_role in (
                ProcessHeartbeat.Role.MARKET_WORKER,
                ProcessHeartbeat.Role.ANALYSIS_WORKER,
            ):
                lane_state, lane_detail = process_is_healthy(lane_role)
                components.append(_component(lane_role, checked_at, lane_state, lane_detail))
        response = Response(
            {
                "status": _overall_status(components),
                "checked_at": checked_at,
                "version": settings.APP_VERSION,
                "components": components,
            }
        )
        response["Cache-Control"] = "no-store"
        return response


class LiveView(APIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: HttpRequest) -> Response:
        response = Response({"status": "UP"})
        response["Cache-Control"] = "no-store"
        return response


class ReadyView(APIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: HttpRequest) -> Response:
        if not database_is_ready():
            response = Response(
                {"status": "DOWN", "reason": "database_unavailable"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
            response["Cache-Control"] = "no-store"
            return response
        if not migrations_are_applied():
            response = Response(
                {"status": "DOWN", "reason": "migrations_pending"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
            response["Cache-Control"] = "no-store"
            return response
        response = Response({"status": "UP"})
        response["Cache-Control"] = "no-store"
        return response
