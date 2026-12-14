from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from jobs.models import Job, JobAttempt, JobStep
from llm.models import BudgetBucket, Usage
from market_data.models import Instrument

pytestmark = [pytest.mark.contract, pytest.mark.django_db]
PATH = "/api/v1/system/jobs"
START = datetime(2026, 12, 1, tzinfo=timezone.utc)
SECRET = "never-return-this"


def job(job_type="FULL_ANALYSIS", status=Job.Status.COMPLETED):
    item = Job.objects.create(
        job_type=job_type,
        status=status,
        request_idempotency_key=uuid4(),
        request_hash=uuid4().hex,
        active_message_id=uuid4(),
        config_snapshot={"analysis": {"selected_roles": ["technical", "fundamental", "synthesis"]}},
        started_at=START,
        finished_at=START + timedelta(seconds=2) if status == Job.Status.COMPLETED else None,
    )
    Job.objects.filter(pk=item.pk).update(created_at=START)
    return item


def attempt(item, number=1, **values):
    row = JobAttempt.objects.create(
        job=item,
        generation=number,
        attempt_number=number,
        attempt_in_generation=1,
        message_id=uuid4(),
        worker_id="test",
        trigger=JobAttempt.Trigger.INITIAL if number == 1 else JobAttempt.Trigger.MANUAL_RETRY,
        **values,
    )
    JobAttempt.objects.filter(pk=row.pk).update(started_at=START)
    return row


def add_usage(item, *, step, outcome, cost=None):
    day, _ = BudgetBucket.objects.get_or_create(kind=BudgetBucket.Kind.DAY, starts_on=START.date())
    month, _ = BudgetBucket.objects.get_or_create(
        kind=BudgetBucket.Kind.MONTH, starts_on=START.date()
    )
    Usage.objects.create(
        invocation_id=uuid4(),
        created_at=START + timedelta(hours=4),
        finished_at=START + timedelta(hours=4, seconds=1)
        if outcome != Usage.State.RESERVED
        else None,
        run_id=uuid4(),
        job_id=item.pk,
        step_key=step,
        generation=1,
        attempt=1,
        route_index=0,
        provider="openai",
        model="fixture",
        actual_model="fixture-snapshot" if cost is not None else None,
        pricing_version="local",
        input_usd_per_million=Decimal("1"),
        output_usd_per_million=Decimal("2"),
        max_prompt_tokens=100,
        max_completion_tokens=20,
        reserved_usd=Decimal("0.001"),
        daily_bucket=day,
        monthly_bucket=month,
        status=outcome,
        settled_usd=cost,
        prompt_tokens=42 if cost is not None else None,
        completion_tokens=12 if cost is not None else None,
    )


def test_graph_distinguishes_planned_nodes_and_safe_attempts():
    item = job()
    evidence_ref = uuid4()
    for number in (1, 2):
        execution = attempt(item, number)
        JobStep.objects.create(
            job=item,
            execution=execution,
            step_id="analysis_technical",
            step_type="AI",
            status=JobStep.Status.COMPLETED if number == 2 else JobStep.Status.FAILED,
            attempt_number=number,
            result={"agent_effect_id": str(evidence_ref), "private": SECRET},
            trace_id="a" * 32,
            error_message=SECRET,
        )

    client = APIClient()
    response = client.get(f"{PATH}/{item.pk}/steps")
    assert response.status_code == 200 and SECRET not in response.content.decode()
    steps = {step["step_id"]: step for step in response.data["steps"]}
    assert steps["analysis_technical"]["dependencies"] == ["analysis_technical_calculation"]
    assert steps["analysis_fundamental"]["dependencies"] == ["analysis_technical_calculation"]
    assert steps["analysis_capture"]["usage"] is None
    assert steps["analysis_synthesis"]["status"] == "PLANNED"
    assert steps["analysis_synthesis"]["latest_attempt"] is None
    assert steps["analysis_technical"]["status"] == "COMPLETED"
    assert steps["analysis_technical"]["latest_attempt"]["references"] == {
        "agent_effect_id": str(evidence_ref)
    }
    assert steps["analysis_technical"]["latest_attempt"]["trace_id"] == "a" * 32
    assert steps["analysis_technical"]["usage"]["known_cost_usd"] is None
    url = steps["analysis_technical"]["executions_url"]
    response = client.get(url, {"page_size": 1})
    assert response.data["count"] == 2
    assert response.data["results"][0]["generation"] == 2
    assert response.data["next"]
    assert client.get(f"{url}?page=1&page=2").status_code == 400
    assert client.get(f"{PATH}/{item.pk}/steps/unknown/executions").status_code == 404


def test_statistics_keep_cost_and_unresolved_exposure_separate():
    completed = job()
    running = job("AI_ANALYSIS", Job.Status.RUNNING)
    attempt(completed, 2)
    active_attempt = attempt(running)
    Job.objects.filter(pk=running.pk).update(active_execution_id=active_attempt.pk)
    JobStep.objects.create(
        job=running,
        execution=active_attempt,
        step_id="analysis_fundamental",
        step_type="AI",
        attempt_number=1,
    )
    add_usage(
        completed, step="analysis_technical", outcome=Usage.State.CHARGED, cost=Decimal("0.00005")
    )
    add_usage(completed, step="analysis_fundamental", outcome=Usage.State.UNKNOWN)
    add_usage(running, step="analysis_fundamental", outcome=Usage.State.RESERVED)
    client = APIClient()
    url = f"{PATH}/statistics"
    bounds = {"from": START.isoformat(), "to": (START + timedelta(days=1)).isoformat()}
    response = client.get(url, {**bounds, "granularity": "hour"})
    assert response.status_code == 200, response.data
    data = response.data
    assert data["status_counts"]["COMPLETED"] == data["active_count"] == 1
    assert data["active_agents"] == {"technical": 0, "fundamental": 1, "synthesis": 0}
    assert data["retry_count"] == 1 and data["average_duration_ms"] == 2000
    assert data["execution_timeline"][0]["retry_count"] == 1
    assert data["usage"] == {
        "calls": 3,
        "unknown_count": 1,
        "reserved_count": 1,
        "known_cost_usd": "0.000050000000",
        "unknown_hold_usd": "0.001000000000",
        "reserved_usd": "0.001000000000",
        "prompt_tokens": 42,
        "completion_tokens": 12,
    }
    assert data["usage_timeline"][0]["bucket"] == "2026-12-01T04:00:00Z"
    assert (
        client.get(url, {**bounds, "agent": "fundamental"}).data["usage"]["known_cost_usd"] is None
    )
    assert client.get(url, {**bounds, "model": "fixture-snapshot"}).data["usage"]["calls"] == 1
    assert client.get(url, {**bounds, "type": "AI_ANALYSIS"}).data["usage"]["calls"] == 1
    assert client.get(PATH, {"agent": "technical", "model": "fixture-snapshot"}).data["count"] == 1
    assert (
        client.get(
            f"{url}?from=2026-12-01T00:00:00Z&to=2026-12-09T00:00:00Z&granularity=hour"
        ).status_code
        == 400
    )
    assert client.get(url, {**bounds, "limit": 9999}).status_code == 400


def test_pending_analysis_history_exposes_its_canonical_instrument():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    pending = job("TECHNICAL_ANALYSIS", Job.Status.PENDING)
    Job.objects.filter(pk=pending.pk).update(
        payload={"instrument_id": str(instrument.pk), "private": SECRET}
    )
    client = APIClient()
    response = client.get(PATH, {"status": "PENDING", "instrument": str(instrument.pk)})
    assert response.status_code == 200 and SECRET not in response.content.decode()
    assert response.data["count"] == 1
    assert response.data["results"][0]["instrument"] == {
        "id": str(instrument.pk),
        "ticker": "AAPL",
        "exchange": "XNAS",
    }


def test_terminal_statistics_bucket_by_finish_and_active_filter_is_per_step():
    finished = job()
    Job.objects.filter(pk=finished.pk).update(created_at=START - timedelta(days=1))
    running = job("AI_ANALYSIS", Job.Status.RUNNING)
    execution = attempt(running)
    Job.objects.filter(pk=running.pk).update(active_execution_id=execution.pk)
    JobStep.objects.create(
        job=running,
        execution=execution,
        step_id="analysis_fundamental",
        step_type="AI",
        attempt_number=1,
    )
    add_usage(
        running, step="analysis_technical", outcome=Usage.State.CHARGED, cost=Decimal("0.001")
    )
    client = APIClient()
    url = f"{PATH}/statistics"
    bounds = {"from": START.isoformat(), "to": (START + timedelta(days=1)).isoformat()}
    data = client.get(url, bounds).data
    assert data["status_counts"]["COMPLETED"] == 1
    assert data["execution_timeline"][0]["bucket"] == "2026-12-01T00:00:00Z"
    assert data["active_agents"]["fundamental"] == 1
    live = client.get(url, {**bounds, "agent": "fundamental"}).data
    assert live["active_count"] == 1 and live["active_agents"]["fundamental"] == 1
    for extra in ({"agent": "technical"}, {"model": "fixture"}):
        data = client.get(url, {**bounds, **extra}).data
        assert data["active_count"] == 0
        assert data["active_agents"]["fundamental"] == 0


def test_domain_worker_health_does_not_hide_behind_legacy_heartbeat(settings, monkeypatch):
    from jobs.heartbeats import touch_process_heartbeat
    from jobs.models import ProcessHeartbeat

    settings.JOB_DOMAIN_LANES_ENABLED = True
    monkeypatch.setattr("config.health.kafka_is_reachable", lambda: (True, None))
    monkeypatch.setattr("config.health.telemetry_is_reachable", lambda: (True, None))
    touch_process_heartbeat(ProcessHeartbeat.Role.WORKER, "legacy")
    touch_process_heartbeat(ProcessHeartbeat.Role.OUTBOX_PUBLISHER, "publisher")
    touch_process_heartbeat(ProcessHeartbeat.Role.MARKET_WORKER, "market")
    client = APIClient()
    response = client.get("/api/v1/system/health").data
    assert response["status"] == "UNKNOWN"
    statuses = {item["name"]: item["status"] for item in response["components"]}
    assert statuses["worker"] == "UP" and statuses["analysis-worker"] == "UNKNOWN"
    touch_process_heartbeat(ProcessHeartbeat.Role.ANALYSIS_WORKER, "analysis")
    assert client.get("/api/v1/system/health").data["status"] == "UP"
