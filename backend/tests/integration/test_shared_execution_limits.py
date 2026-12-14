from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier, Event
from uuid import uuid4

import httpx
import pytest
from django.db import connection, connections
from django.utils import timezone

from jobs.application import enqueue_job_command
from jobs.command_routing import ANALYSIS_COMMANDS, MARKET_COMMANDS, PYTHON_COMMANDS
from jobs.models import Inbox, Job, JobAttempt
from jobs.worker import JobWorker
from market_data import provider_admission
from market_data.provider_port import ProviderError, ProviderErrorCode
from market_data.providers.twelve_data import TwelveDataAdapter

pytestmark = pytest.mark.integration


def _queue(job_type):
    job = Job.objects.create(
        job_type=job_type,
        status=Job.Status.PENDING,
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash=uuid4().hex,
    )
    enqueue_job_command(job, attempt=1)
    return job


def test_worker_pools_admit_concurrently_without_spending_an_attempt_on_saturation(settings):
    settings.JOB_LANE_LIMITS_ENABLED = True
    settings.JOB_DOMAIN_LANES_ENABLED = True
    settings.JOB_IMPORT_CONCURRENCY = 1
    settings.JOB_PYTHON_CONCURRENCY = 1
    settings.JOB_LLM_CONCURRENCY = 1
    technical, competing = (_queue("TECHNICAL_ANALYSIS") for _ in range(2))
    full = _queue("FULL_ANALYSIS")
    ai_only = _queue("AI_ANALYSIS")
    import_job = _queue("MARKET_IMPORT")
    competing_import = _queue("MARKET_IMPORT")
    start = Barrier(2, timeout=5)

    def claim_in_peer(job):
        try:
            start.wait()
            return JobWorker(command_topic=PYTHON_COMMANDS).claim(job.active_message_id)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = tuple(pool.map(claim_in_peer, (technical, competing)))
    assert sum(claim is False for claim in claims) == 1
    assert sum(bool(claim) for claim in claims) == 1

    analysis = JobWorker(command_topic=ANALYSIS_COMMANDS)
    market = JobWorker(command_topic=MARKET_COMMANDS)
    python = JobWorker(command_topic=PYTHON_COMMANDS)
    assert analysis.claim(full.active_message_id) is False
    assert analysis.claim(ai_only.active_message_id)
    assert market.claim(import_job.active_message_id)
    assert market.claim(competing_import.active_message_id) is False
    for deferred in (full, competing_import):
        deferred.refresh_from_db()
        assert deferred.status == Job.Status.PENDING and deferred.attempt_count == 0
        assert not Inbox.objects.filter(message_id=deferred.active_message_id).exists()

    # A saturated AI pool does not block a standalone Python job.
    expired = timezone.now() - timedelta(seconds=1)
    technical_jobs = Job.objects.filter(job_type="TECHNICAL_ANALYSIS", status=Job.Status.RUNNING)
    technical_jobs.update(lease_until=expired)
    assert analysis.claim(full.active_message_id) is False
    waiting_technical = Job.objects.get(job_type="TECHNICAL_ANALYSIS", status=Job.Status.PENDING)
    assert python.claim(waiting_technical.active_message_id)
    # Eligibility uses live leases; this does not change or recover the old jobs.
    technical_jobs.update(lease_until=expired)
    Job.objects.filter(pk=ai_only.pk).update(lease_until=expired)
    assert analysis.claim(full.active_message_id)
    assert JobAttempt.objects.filter(job=full).count() == 1


def test_provider_slots_and_rolling_rate_are_shared_across_database_connections(
    settings, monkeypatch
):
    settings.MARKET_DATA_SHARED_LIMITS = True
    settings.TWELVE_DATA_REQUEST_CONCURRENCY = 1
    settings.TWELVE_DATA_REQUESTS_PER_MINUTE = 2
    acquired, complete = Event(), Event()
    calls = []

    def respond(request):
        assert not connection.in_atomic_block
        calls.append(request.url.path)
        if len(calls) == 1:
            acquired.set()
            assert complete.wait(8)
        return httpx.Response(200, json={"status": "ok"})

    def request():
        adapter = TwelveDataAdapter(
            api_key="fixture-credential", transport=httpx.MockTransport(respond)
        )
        return adapter._fetch({"symbol": "AAPL"}, endpoint="quote")

    def from_peer():
        try:
            return request()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(from_peer)
        try:
            assert acquired.wait(8)
            with pytest.raises(ProviderError) as denied:
                request()
            assert denied.value.code == ProviderErrorCode.RATE_LIMITED
            assert denied.value.retry_after_seconds == 1
            with provider_admission.provider_request_slot("ALPACA"):
                pass
            assert calls == ["/quote"]
        finally:
            complete.set()
        assert pending.result(timeout=8) == {"status": "ok"}

    assert request() == {"status": "ok"}
    with pytest.raises(ProviderError) as denied:
        request()
    assert denied.value.code == ProviderErrorCode.RATE_LIMITED
    assert 1 <= denied.value.retry_after_seconds <= 60
    assert len(calls) == 2

    next_minute = timezone.now() + timedelta(seconds=61)
    monkeypatch.setattr(provider_admission.timezone, "now", lambda: next_minute)
    assert request() == {"status": "ok"}
    assert len(calls) == 3


def test_provider_renewal_extends_the_live_lease_without_resurrecting_a_released_slot(monkeypatch):
    from market_data.models import ProviderAdmissionState

    now = timezone.now()
    monkeypatch.setattr(provider_admission.timezone, "now", lambda: now)
    provider_admission._admit("ALPACA", "slot")
    with_lease = now + timedelta(minutes=4)
    monkeypatch.setattr(provider_admission.timezone, "now", lambda: with_lease)
    assert provider_admission._renew("ALPACA", "slot")
    state = ProviderAdmissionState.objects.get(provider="ALPACA")
    assert state.active_slots["slot"] == (with_lease + timedelta(minutes=5)).isoformat()
    provider_admission._release("ALPACA", "slot")
    assert not provider_admission._renew("ALPACA", "slot")


def test_cancelled_job_keeps_llm_pool_capacity_until_inflight_call_settles(settings):
    from decimal import Decimal
    from llm.budget import BudgetLimits, InvocationIdentity, Pricing, reserve, settle

    settings.JOB_LANE_LIMITS_ENABLED = True
    settings.JOB_LLM_CONCURRENCY = 1
    first = _queue("AI_ANALYSIS")
    second = _queue("AI_ANALYSIS")
    worker = JobWorker()
    assert worker.claim(first.active_message_id)
    invocation = uuid4()
    assert reserve(
        InvocationIdentity(
            invocation_id=invocation,
            run_id=uuid4(),
            job_id=first.pk,
            generation=1,
            attempt=1,
            step_key="analysis_technical",
            route_index=0,
            provider="openai",
            model="fixture",
        ),
        limits=BudgetLimits(Decimal("1"), Decimal("1")),
        pricing=Pricing("fixture", Decimal("1"), Decimal("1")),
        max_prompt_tokens=100,
        max_completion_tokens=50,
    )
    Job.objects.filter(pk=first.pk).update(status=Job.Status.CANCELLED, lease_until=None)
    assert worker.claim(second.active_message_id) is False
    settle(invocation, outcome="CHARGED", prompt_tokens=42, completion_tokens=12)
    assert worker.claim(second.active_message_id)
