from __future__ import annotations

from time import monotonic
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from jobs.models import Inbox, Job, JobAttempt, JobStep, Outbox, ProcessHeartbeat
from jobs.worker import JobWorker
from config import health
from django.core.management import call_command
from jobs.maintenance import cleanup_terminal_jobs
from django.utils import timezone
from datetime import timedelta


pytestmark = [pytest.mark.django_db, pytest.mark.unit]


def test_health_aggregates_component_states_without_false_green(monkeypatch):
    monkeypatch.setattr(health, "database_is_ready", lambda: False)
    monkeypatch.setattr(health, "kafka_is_reachable", lambda: (False, "broker_unavailable"))
    monkeypatch.setattr(health, "telemetry_is_reachable", lambda: (True, None))
    stale_at = timezone.now() - timedelta(
        seconds=health.settings.HEALTH_PROCESS_HEARTBEAT_MAX_AGE + 1
    )
    ProcessHeartbeat.objects.bulk_create(
        [
            ProcessHeartbeat(
                role=ProcessHeartbeat.Role.WORKER,
                instance_id="worker-stale",
                started_at=stale_at,
                heartbeat_at=stale_at,
            ),
            ProcessHeartbeat(
                role=ProcessHeartbeat.Role.OUTBOX_PUBLISHER,
                instance_id="outbox-stale",
                started_at=stale_at,
                heartbeat_at=stale_at,
            ),
        ]
    )

    response = APIClient().get("/api/v1/system/health")

    assert response.status_code == 200
    assert response.data["status"] == "DEGRADED"
    assert {item["name"]: item["status"] for item in response.data["components"]} == {
        "api": "UP",
        "database": "DOWN",
        "kafka": "DOWN",
        "worker": "DOWN",
        "outbox": "DOWN",
        "telemetry": "UP",
    }
    assert response.data["components"][1]["detail"] == "database_unavailable"


def test_health_reports_unknown_when_optional_telemetry_probe_is_unconfigured(monkeypatch):
    monkeypatch.setattr(health, "database_is_ready", lambda: True)
    monkeypatch.setattr(health, "kafka_is_reachable", lambda: (True, None))
    monkeypatch.setattr(health, "telemetry_is_reachable", lambda: (None, "not_configured"))

    response = APIClient().get("/api/v1/system/health")

    assert response.data["status"] == "UNKNOWN"
    telemetry = next(item for item in response.data["components"] if item["name"] == "telemetry")
    assert telemetry["status"] == "UNKNOWN"


def test_database_health_probe_uses_bounded_connection_timeout(monkeypatch):
    options = health.connection.settings_dict.setdefault("OPTIONS", {})
    original_timeout = options.get("connect_timeout")
    observed = {}

    def stalled_connection():
        observed["connect_timeout"] = health.connection.settings_dict["OPTIONS"]["connect_timeout"]
        raise TimeoutError("database connection timed out")

    monkeypatch.setattr(health.connection, "close", lambda: None)
    monkeypatch.setattr(health.connection, "ensure_connection", stalled_connection)

    started_at = monotonic()
    assert health.database_is_ready() is False

    assert monotonic() - started_at < 0.1
    assert observed["connect_timeout"] == health.settings.HEALTH_DATABASE_CONNECT_TIMEOUT
    assert options.get("connect_timeout") == original_timeout


def _create(mode: str = "SUCCESS", key=None):
    client = APIClient()
    csrf = client.get("/api/v1/system/csrf")
    response = client.post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": mode},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
        HTTP_X_CSRFTOKEN=csrf.data["csrf_token"],
    )
    return client, response


def test_accepts_diagnostic_and_persists_job_and_command_atomically():
    _, response = _create()

    assert response.status_code == 202
    job = Job.objects.get(pk=response.data["job_id"])
    command = Outbox.objects.get(message_id=job.active_message_id)
    assert job.status == Job.Status.PENDING
    assert command.topic == "system.commands"
    assert command.payload["payload"]["generation"] == 1
    assert command.payload["payload"]["mode"] == "SUCCESS"


def test_same_idempotency_key_replays_and_conflicting_body_is_rejected():
    key = uuid4()
    _, first = _create(key=key)
    _, replay = _create(key=key)
    _, conflict = _create(mode="FAILURE_ALWAYS", key=key)

    assert first.status_code == replay.status_code == 202
    assert replay.data["job_id"] == first.data["job_id"]
    assert conflict.status_code == 409
    assert conflict.data["type"] == "urn:traiding:error:idempotency-conflict"
    assert Job.objects.count() == 1


def test_invalid_mode_does_not_enqueue_a_job():
    _, response = _create(mode="NOPE")

    assert response.status_code == 400
    assert Job.objects.count() == 0
    assert Outbox.objects.count() == 0


def test_status_returns_result_after_worker_completion():
    client, accepted = _create()
    JobWorker().run_once()

    response = client.get(f"/api/v1/system/jobs/{accepted.data['job_id']}")

    assert response.status_code == 200
    assert response.data["status"] == "COMPLETED"
    assert response.data["result"] == {
        "check": "SHA256",
        "checksum": "924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5",
    }


def test_unknown_job_is_a_problem_detail_404():
    response = APIClient().get(f"/api/v1/system/jobs/{uuid4()}")

    assert response.status_code == 404
    assert response.data["type"] == "urn:traiding:error:job-not-found"


def test_failure_once_retries_and_completes():
    client, accepted = _create(mode="FAILURE_ONCE")
    worker = JobWorker()

    worker.run_once()
    assert Job.objects.get(pk=accepted.data["job_id"]).status == Job.Status.RETRYING
    worker.run_once()

    job = Job.objects.get(pk=accepted.data["job_id"])
    assert job.status == Job.Status.COMPLETED
    assert job.attempt_count == 2
    assert list(JobAttempt.objects.filter(job=job).values_list("status", flat=True)) == [
        JobAttempt.Status.FAILED,
        JobAttempt.Status.COMPLETED,
    ]
    assert client.get(f"/api/v1/system/jobs/{job.pk}").data["result"]["check"] == "SHA256"


def test_flow_step_history_keeps_failed_and_successful_outcomes():
    _, accepted = _create(mode="FAILURE_ONCE")
    worker = JobWorker()

    worker.run_once()
    worker.run_once()

    steps = list(
        JobStep.objects.filter(job_id=accepted.data["job_id"])
        .order_by("attempt_number")
        .values("attempt_number", "status", "result", "error_code", "error_message")
    )
    assert steps == [
        {
            "attempt_number": 1,
            "status": JobStep.Status.FAILED,
            "result": {
                "status": "FAILED",
                "step": "diagnostic_checksum",
                "error_code": "FLOW_STEP_FAILED",
            },
            "error_code": "FLOW_STEP_FAILED",
            "error_message": "Diagnostic Flow failed",
        },
        {
            "attempt_number": 2,
            "status": JobStep.Status.COMPLETED,
            "result": {
                "status": "SUCCEEDED",
                "step": "diagnostic_checksum",
                "check": "SHA256",
                "checksum": "924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5",
            },
            "error_code": None,
            "error_message": None,
        },
    ]


def test_failure_always_is_terminal_after_three_attempts():
    _, accepted = _create(mode="FAILURE_ALWAYS")
    worker = JobWorker()

    for _ in range(3):
        worker.run_once()

    job = Job.objects.get(pk=accepted.data["job_id"])
    assert job.status == Job.Status.FAILED
    assert job.attempt_count == 3
    assert JobAttempt.objects.filter(job=job).count() == 3
    assert Inbox.objects.filter(outcome=Inbox.Outcome.FAILED).exists()


def test_stale_execution_cannot_write_a_result():
    _, accepted = _create()
    worker = JobWorker()
    job = Job.objects.get(pk=accepted.data["job_id"])
    command = Outbox.objects.get(message_id=job.active_message_id)
    claimed = worker.claim(command.message_id)
    assert claimed is not None

    Job.objects.filter(pk=claimed.job_id).update(
        generation=claimed.generation + 1,
        active_message_id=uuid4(),
        status=Job.Status.PENDING,
        active_execution_id=None,
    )

    assert worker.finalize_success(claimed, {"check": "SHA256", "checksum": "stale"}) is False
    job = Job.objects.get(pk=claimed.job_id)
    assert job.result is None
    assert job.status == Job.Status.PENDING


def test_duplicate_finalization_creates_one_business_effect():
    _, accepted = _create()
    worker = JobWorker()
    job = Job.objects.get(pk=accepted.data["job_id"])
    claimed = worker.claim(job.active_message_id)
    assert claimed is not None

    result = {"check": "SHA256", "checksum": "result"}
    assert worker.finalize_success(claimed, result) is True
    assert worker.finalize_success(claimed, {"check": "SHA256", "checksum": "duplicate"}) is False

    job.refresh_from_db()
    assert job.result == result
    assert JobAttempt.objects.filter(job=job, status=JobAttempt.Status.COMPLETED).count() == 1
    assert Inbox.objects.filter(message_id=claimed.message_id).count() == 1
    assert Outbox.objects.filter(topic="system.events", message_key=str(job.pk)).count() == 1


def test_expired_execution_cannot_write_a_result():
    _, accepted = _create()
    worker = JobWorker()
    job = Job.objects.get(pk=accepted.data["job_id"])
    command = Outbox.objects.get(message_id=job.active_message_id)
    claimed = worker.claim(command.message_id)
    assert claimed is not None

    from django.utils import timezone

    Job.objects.filter(pk=claimed.job_id).update(lease_until=timezone.now())

    assert worker.finalize_success(claimed, {"check": "SHA256", "checksum": "stale"}) is False
    job = Job.objects.get(pk=claimed.job_id)
    assert job.result is None
    assert job.status == Job.Status.RUNNING


def test_csrf_endpoint_returns_token_and_sets_cookie():
    client = APIClient()

    response = client.get("/api/v1/system/csrf")

    assert response.status_code == 200
    assert response.data["csrf_token"]
    assert "csrftoken" in response.cookies


def test_mutation_without_csrf_token_is_rejected_before_enqueue():
    client = APIClient(enforce_csrf_checks=True)

    response = client.post(
        "/api/v1/system/diagnostics/jobs",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    assert response.status_code == 403
    assert Job.objects.count() == 0


def test_jobs_are_paginated_and_filtered():
    client = APIClient()
    csrf = client.get("/api/v1/system/csrf").data["csrf_token"]
    for mode in ("SUCCESS", "FAILURE_ALWAYS"):
        client.post(
            "/api/v1/system/diagnostics/jobs",
            {"mode": mode},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
            HTTP_X_CSRFTOKEN=csrf,
        )

    response = client.get("/api/v1/system/jobs?status=PENDING&page=1&page_size=1")

    assert response.status_code == 200
    assert response.data["count"] == 2
    assert len(response.data["results"]) == 1
    assert response["Cache-Control"] == "no-store"


def test_execution_history_is_paginated_and_newest_first():
    client, accepted = _create(mode="FAILURE_ONCE")
    worker = JobWorker()
    worker.run_once()
    worker.run_once()

    response = client.get(f"/api/v1/system/jobs/{accepted.data['job_id']}/executions")

    assert response.status_code == 200
    assert [item["attempt_number"] for item in response.data["results"]] == [2, 1]
    assert response["Cache-Control"] == "no-store"


def test_manual_retry_is_idempotent_and_creates_a_new_generation():
    client, accepted = _create(mode="FAILURE_ALWAYS")
    worker = JobWorker()
    for _ in range(3):
        worker.run_once()

    key = str(uuid4())
    first = client.post(
        f"/api/v1/system/jobs/{accepted.data['job_id']}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=key,
        HTTP_X_CSRFTOKEN=client.get("/api/v1/system/csrf").data["csrf_token"],
    )
    replay = client.post(
        f"/api/v1/system/jobs/{accepted.data['job_id']}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=key,
        HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value,
    )

    assert first.status_code == replay.status_code == 202
    assert first.data == replay.data
    job = Job.objects.get(pk=accepted.data["job_id"])
    assert job.generation == 2
    assert job.payload["mode"] == "FAILURE_ALWAYS"
    assert job.config_snapshot["effective_mode"] == "SUCCESS"
    assert Outbox.objects.filter(topic="system.commands", message_key=str(job.id)).count() == 4


def test_manual_retry_history_is_labeled_as_manual_retry():
    client, accepted = _create(mode="FAILURE_ALWAYS")
    worker = JobWorker()
    for _ in range(3):
        worker.run_once()

    response = client.post(
        f"/api/v1/system/jobs/{accepted.data['job_id']}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        HTTP_X_CSRFTOKEN=client.get("/api/v1/system/csrf").data["csrf_token"],
    )
    assert response.status_code == 202

    worker.run_once()
    retry_attempt = (
        JobAttempt.objects.filter(job_id=accepted.data["job_id"])
        .order_by("-attempt_number")
        .first()
    )
    assert retry_attempt is not None
    assert retry_attempt.trigger == JobAttempt.Trigger.MANUAL_RETRY


def test_job_detail_uses_attempt_count_and_history_endpoint_for_attempts():
    client, accepted = _create(mode="FAILURE_ONCE")
    worker = JobWorker()
    worker.run_once()
    worker.run_once()

    detail = client.get(f"/api/v1/system/jobs/{accepted.data['job_id']}")
    history = client.get(f"/api/v1/system/jobs/{accepted.data['job_id']}/executions")

    assert detail.status_code == 200
    assert detail.data["attempt_count"] == 2
    assert "attempts" not in detail.data
    assert [item["attempt_number"] for item in history.data["results"]] == [2, 1]


def test_retry_of_active_job_returns_problem_details():
    client, accepted = _create()
    response = client.post(
        f"/api/v1/system/jobs/{accepted.data['job_id']}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        HTTP_X_CSRFTOKEN=client.get("/api/v1/system/csrf").data["csrf_token"],
    )

    assert response.status_code == 409
    assert response.data["type"] == "urn:traiding:error:job-not-retryable"
    assert response["Content-Type"].startswith("application/problem+json")


def test_claim_persists_step_monitoring_and_heartbeat_renews_active_attempt():
    _, accepted = _create()
    worker = JobWorker(worker_id="heartbeat-worker")
    job = Job.objects.get(pk=accepted.data["job_id"])
    command = Outbox.objects.get(message_id=job.active_message_id)
    claimed = worker.claim(command.message_id)

    assert claimed is not None
    step = JobStep.objects.get(execution_id=claimed.execution_id)
    assert step.step_id == "diagnostic_checksum"
    assert step.status == JobStep.Status.RUNNING
    assert worker.heartbeat(claimed) is True
    step.refresh_from_db()
    assert step.heartbeat_at is not None


def test_reap_expired_leases_command_interrupts_attempt_before_manual_retry():
    client, accepted = _create()
    worker = JobWorker(worker_id="dead-worker")
    job = Job.objects.get(pk=accepted.data["job_id"])
    claimed = worker.claim(job.active_message_id)
    assert claimed
    Job.objects.filter(pk=job.pk).update(lease_until=timezone.now() - timedelta(seconds=1))
    assert JobAttempt.objects.get(pk=claimed.execution_id).status == JobAttempt.Status.RUNNING

    call_command("reap_expired_leases")
    job.refresh_from_db()
    assert job.status == Job.Status.INTERRUPTED
    assert Outbox.objects.filter(topic="system.commands", message_key=str(job.pk)).count() == 1
    assert JobAttempt.objects.get(pk=claimed.execution_id).status == JobAttempt.Status.INTERRUPTED
    assert (
        JobStep.objects.get(execution_id=claimed.execution_id).status == JobStep.Status.INTERRUPTED
    )
    assert worker.finalize_success(claimed, {"check": "SHA256", "checksum": "stale"}) is False
    response = client.post(
        f"/api/v1/system/jobs/{job.pk}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        HTTP_X_CSRFTOKEN=client.get("/api/v1/system/csrf").data["csrf_token"],
    )
    assert response.status_code == 202
    job.refresh_from_db()
    assert job.status == Job.Status.PENDING
    assert job.generation == claimed.generation + 1


def test_late_expired_attempt_cannot_resume_after_new_attempt_commits():
    client, accepted = _create()
    worker = JobWorker(worker_id="dead-worker")
    job = Job.objects.get(pk=accepted.data["job_id"])
    stale = worker.claim(job.active_message_id)
    assert stale
    Job.objects.filter(pk=job.pk).update(lease_until=timezone.now() - timedelta(seconds=1))
    call_command("reap_expired_leases")

    response = client.post(
        f"/api/v1/system/jobs/{job.pk}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        HTTP_X_CSRFTOKEN=client.get("/api/v1/system/csrf").data["csrf_token"],
    )
    assert response.status_code == 202
    worker.run_once()
    assert worker.finalize_success(stale, {"check": "SHA256", "checksum": "stale"}) is False

    job.refresh_from_db()
    assert job.status == Job.Status.COMPLETED
    assert (
        job.result["checksum"] == "924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5"
    )
    assert JobAttempt.objects.filter(job=job).count() == 2
    assert JobStep.objects.filter(job=job).count() == 2


def test_retention_deletes_old_terminal_jobs_but_not_pending_jobs_or_outbox():
    _, accepted = _create()
    terminal = Job.objects.get(pk=accepted.data["job_id"])
    terminal.status = Job.Status.COMPLETED
    terminal.finished_at = timezone.now() - timedelta(days=31)
    terminal.save(update_fields=["status", "finished_at", "updated_at"])
    Outbox.objects.filter(message_key=str(terminal.pk)).update(published_at=timezone.now())
    _, pending = _create()

    assert cleanup_terminal_jobs(now=timezone.now()) == 1
    assert not Job.objects.filter(pk=terminal.pk).exists()
    assert Job.objects.filter(pk=pending.data["job_id"]).exists()
    assert Outbox.objects.filter(message_key=pending.data["job_id"]).exists()
