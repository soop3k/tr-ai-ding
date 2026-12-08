from __future__ import annotations

from uuid import uuid4

import pytest
from pytest_bdd import given, parsers, scenarios, then, when
from rest_framework.test import APIClient

from jobs.models import Inbox, Job, JobAttempt, Outbox
from jobs.worker import JobWorker


pytestmark = [pytest.mark.django_db, pytest.mark.bdd]

scenarios("../features/system.feature")


@pytest.fixture
def system_context() -> dict[str, object]:
    return {}


def _submit(mode: str) -> tuple[APIClient, object]:
    client = APIClient()
    response = client.post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": mode},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    return client, response


def _job(context: dict[str, object]) -> Job:
    return Job.objects.get(pk=context["job_id"])


def _run_until_idle(worker: JobWorker) -> None:
    while worker.run_once():
        if not Outbox.objects.filter(topic="system.commands", claimed_at__isnull=True).exists():
            break


@given("the diagnostic API is available")
def diagnostic_api_is_available() -> None:
    pass


@when(parsers.parse('a client submits a "{mode}" diagnostic request'))
def client_submits_request(system_context: dict[str, object], mode: str) -> None:
    client, response = _submit(mode)
    system_context.update(client=client, response=response, job_id=response.data.get("job_id"))


@given(parsers.parse('an accepted "{mode}" diagnostic job'))
def accepted_diagnostic_job(system_context: dict[str, object], mode: str) -> None:
    client, response = _submit(mode)
    assert response.status_code == 202
    system_context.update(client=client, response=response, job_id=response.data["job_id"])


@given('an accepted "SUCCESS" diagnostic job claimed by a worker')
def accepted_job_claimed_by_worker(system_context: dict[str, object]) -> None:
    accepted_diagnostic_job(system_context, "SUCCESS")
    job = _job(system_context)
    command = Outbox.objects.get(message_id=job.active_message_id)
    claimed = JobWorker(worker_id="bdd-worker").claim(command.message_id)
    assert claimed is not None
    system_context["claimed"] = claimed


@when("the worker completes the command")
def worker_completes_command(system_context: dict[str, object]) -> None:
    system_context["worker"] = JobWorker(worker_id="bdd-worker")
    assert system_context["worker"].run_once() is True


@when("the same command is delivered again")
def same_command_is_delivered_again(system_context: dict[str, object]) -> None:
    job = _job(system_context)
    system_context["duplicate_claim"] = system_context["worker"].claim(job.active_message_id)


@when("the worker processes the command until no command remains")
def worker_processes_until_idle(system_context: dict[str, object]) -> None:
    worker = JobWorker(worker_id="bdd-worker")
    _run_until_idle(worker)


@when("a newer generation becomes active before the worker finalizes")
def newer_generation_becomes_active(system_context: dict[str, object]) -> None:
    claimed = system_context["claimed"]
    Job.objects.filter(pk=claimed.job_id).update(
        generation=claimed.generation + 1,
        active_message_id=uuid4(),
        status=Job.Status.PENDING,
        active_execution_id=None,
    )
    system_context["stale_result"] = JobWorker(worker_id="bdd-worker").finalize_success(
        claimed,
        {"check": "SHA256", "checksum": "stale"},
    )


@when("the client polls the accepted job")
def client_polls_accepted_job(system_context: dict[str, object]) -> None:
    system_context["poll_response"] = system_context["client"].get(
        f"/api/v1/system/jobs/{system_context['job_id']}"
    )


@then("the API responds with 202 Accepted")
def api_responds_accepted(system_context: dict[str, object]) -> None:
    assert system_context["response"].status_code == 202


@then("the accepted job is pending with one command in the outbox")
def accepted_job_is_pending(system_context: dict[str, object]) -> None:
    job = _job(system_context)
    assert job.status == Job.Status.PENDING
    assert Outbox.objects.filter(message_id=job.active_message_id).count() == 1


@then("the duplicate delivery is ignored")
def duplicate_delivery_is_ignored(system_context: dict[str, object]) -> None:
    assert system_context["duplicate_claim"] is None
    assert Inbox.objects.filter(message_id=_job(system_context).active_message_id).count() == 1


@then("the job has exactly one execution attempt")
def job_has_one_attempt(system_context: dict[str, object]) -> None:
    assert JobAttempt.objects.filter(job=_job(system_context)).count() == 1


@then("the job is completed after two execution attempts")
def job_completed_after_two_attempts(system_context: dict[str, object]) -> None:
    job = _job(system_context)
    assert job.status == Job.Status.COMPLETED
    assert job.attempt_count == 2


@then("the first attempt is failed and the second attempt is completed")
def retry_attempts_have_expected_states(system_context: dict[str, object]) -> None:
    statuses = list(
        JobAttempt.objects.filter(job=_job(system_context))
        .order_by("attempt_number")
        .values_list("status", flat=True)
    )
    assert statuses == [JobAttempt.Status.FAILED, JobAttempt.Status.COMPLETED]


@then("the stale worker result is rejected")
def stale_worker_result_is_rejected(system_context: dict[str, object]) -> None:
    assert system_context["stale_result"] is False


@then("the job has no result")
def job_has_no_result(system_context: dict[str, object]) -> None:
    assert _job(system_context).result is None


@then("the job is failed after three execution attempts")
def job_failed_after_three_attempts(system_context: dict[str, object]) -> None:
    job = _job(system_context)
    assert job.status == Job.Status.FAILED
    assert job.attempt_count == 3


@then("every execution attempt is failed")
def every_attempt_is_failed(system_context: dict[str, object]) -> None:
    assert not JobAttempt.objects.filter(job=_job(system_context)).exclude(
        status=JobAttempt.Status.FAILED
    ).exists()


@then("the polling response is completed")
def polling_response_is_completed(system_context: dict[str, object]) -> None:
    assert system_context["poll_response"].status_code == 200
    assert system_context["poll_response"].data["status"] == Job.Status.COMPLETED


@then("the polling response contains the deterministic SHA-256 result")
def polling_response_contains_result(system_context: dict[str, object]) -> None:
    assert system_context["poll_response"].data["result"] == {
        "check": "SHA256",
        "checksum": "924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5",
    }
