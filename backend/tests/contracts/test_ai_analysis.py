from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from analysis.evidence import EvidenceBundle
from analysis.models import AIAnalysisRun, InputSnapshot
from analysis.persistence import EffectiveRunConfig, RouteSnapshot, freeze_inputs
from jobs.maintenance import JOB_RETENTION_DAYS, cleanup_terminal_jobs
from jobs.models import Job, Outbox
from llm.budget import (
    BudgetLimits,
    InvocationIdentity,
    Pricing,
    SanitizedPayload,
    reserve,
    settle,
)
from llm.configuration import RouterConfig
from llm.models import CallPayload
from market_data.models import Instrument
from technical_analysis.models import AnalysisRun, AnalysisSnapshot

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


@pytest.fixture
def configured(settings, monkeypatch):
    settings.LLM_ROUTER_CONFIG = RouterConfig.model_validate(
        {
            "version": "test-version",
            "daily_usd": "1",
            "monthly_usd": "2",
            "default_route": "first",
            "override_routes": ["first"],
            "routes": {
                "first": {
                    "provider": "openai",
                    "model": "controlled-model",
                    "pricing_version": "test-pricing",
                    "input_usd_per_million": "10",
                    "output_usd_per_million": "10",
                },
            },
        }
    )
    monkeypatch.setenv("OPENAI_API_KEY", "never-expose-contract-secret")


@pytest.fixture
def instrument():
    return Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )


def _post(client, path, body, key=None):
    return client.post(path, body, format="json", HTTP_IDEMPOTENCY_KEY=str(key or uuid4()))


def test_full_relative_intent_is_stable_and_conflicting_replay_is_problem(
    configured, instrument, settings
):
    client = APIClient()
    path = "/api/v1/analysis/runs"
    body = {
        "instrument_id": str(instrument.pk),
        "interval": "1D",
        "history_days": 20,
        "agents": ["technical"],
        "model_overrides": {
            "technical": {"route": "first", "temperature": 0.1, "max_output_tokens": 128}
        },
        "configuration": {
            "main_interval": "1D",
            "main_history_days": 90,
            "confirmation_interval": "1h",
            "confirmation_history_days": 60,
            "layers": {"main": ["ema20"], "confirmation": ["ema50"]},
        },
        "indicators": {"sma": {"period": 5}},
    }
    key = uuid4()
    accepted = _post(client, path, body, key)
    assert accepted.status_code == 202, accepted.data
    assert accepted["Location"] == accepted.data["status_url"]
    replay = _post(client, path, body, key)
    equivalent = _post(client, path, body)
    assert replay.status_code == equivalent.status_code == 202
    assert accepted.data == replay.data == equivalent.data
    conflict = _post(client, path, {**body, "history_days": 21}, key)
    assert conflict.status_code == 409
    assert conflict["Content-Type"].startswith("application/problem+json")
    job = Job.objects.get(pk=accepted.data["job_id"])
    assert job.job_type == "FULL_ANALYSIS"
    assert (
        Outbox.objects.get(message_id=job.active_message_id).payload["message_type"]
        == "RunFullAnalysis"
    )
    frozen = job.config_snapshot["analysis"]
    assert frozen["selected_roles"] == ["technical"]
    assert frozen["routes"]["technical"]["primary"] == "first"
    assert Decimal(frozen["routes"]["technical"]["temperature"]) == Decimal("0.1")
    assert frozen["routes"]["technical"]["max_output_tokens"] == 128
    assert job.payload["configuration"]["confirmation_interval"] == "1h"
    settings_route = settings.LLM_ROUTER_CONFIG.routes["first"]
    assert settings_route.temperature == 0
    assert settings_route.max_output_tokens == 1024
    assert Job.objects.count() == 1
    assert b"never-expose-contract-secret" not in repr(job.config_snapshot).encode()


def test_full_bounds_and_role_dependencies_reject_before_enqueue(configured, instrument):
    client = APIClient()
    path = "/api/v1/analysis/runs"
    valid = {"instrument_id": str(instrument.pk), "interval": "5m"}
    for invalid in (
        {"history_days": 31},
        {"agents": ["synthesis"]},
        {"agents": ["technical", "technical"]},
        {
            "agents": ["technical"],
            "model_overrides": {"fundamental": {"route": "first"}},
        },
        {"model_overrides": {"technical": {"route": "unknown"}}},
        {"model_overrides": {"technical": {"temperature": "0.5"}}},
        {"model_overrides": {"technical": {"route": "first", "max_output_tokens": 1025}}},
        {"model_overrides": {"technical": {"provider_secret": "never-echo-input"}}},
        {"technical_run_id": str(uuid4())},
        {"indicators": {"never-echo-input": {}}},
    ):
        result = _post(client, path, {**valid, **invalid})
        assert result.status_code == 400, invalid
        assert b"never-echo-input" not in result.content
    assert not Outbox.objects.exists()
    assert not Job.objects.exists()


def test_full_start_with_unknown_instrument_does_not_enqueue(configured):
    result = _post(
        APIClient(),
        "/api/v1/analysis/runs",
        {"instrument_id": str(uuid4()), "interval": "1D", "agents": ["technical"]},
    )
    assert result.status_code == 404
    assert result.data["type"].endswith("instrument-not-found")
    assert not Job.objects.exists()
    assert not Outbox.objects.exists()


def test_ai_start_requires_same_instrument_completed_technical_run(configured, instrument):
    now = timezone.now()
    snapshot = AnalysisSnapshot.objects.create(
        instrument=instrument,
        interval="1D",
        instrument_timezone="UTC",
        candles=[],
        requested_from=now - timedelta(days=5),
        requested_to=now,
        content_hash="a" * 64,
        config_version="technical-v1",
    )
    technical = AnalysisRun.objects.create(
        instrument=instrument, input_snapshot=snapshot, status=AnalysisRun.Status.COMPLETED
    )
    different = Instrument.objects.create(
        ticker="IBM", exchange="XNYS", currency="USD", instrument_type="STOCK", name="IBM"
    )
    client = APIClient()
    path = "/api/v1/analysis/ai-runs"
    identity = {"instrument_id": str(instrument.pk), "technical_run_id": str(technical.pk)}
    denial = _post(client, path, {**identity, "instrument_id": str(different.pk)})
    assert denial.status_code == 400
    assert denial.data["type"].endswith("invalid-evidence")
    accepted = _post(client, path, identity)
    assert accepted.status_code == 202, accepted.data
    job = Job.objects.get(pk=accepted.data["job_id"])
    assert job.payload["technical_run_id"] == str(technical.pk)
    assert (
        Outbox.objects.get(message_id=job.active_message_id).payload["message_type"]
        == "RunAIAnalysis"
    )
    assert client.get(f"/api/v1/analysis/runs/{technical.pk}").data["status"] == "COMPLETED"
    assert "kind" not in client.get(f"/api/v1/analysis/runs/{technical.pk}/snapshot").data


def test_cancellation_replay_and_snapshot_usage_without_false_success(configured, instrument):
    client = APIClient()
    accepted = _post(
        client,
        "/api/v1/analysis/runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "agents": ["technical"],
        },
    )
    job = Job.objects.get(pk=accepted.data["job_id"])
    now = timezone.now()
    evidence = EvidenceBundle.model_validate(
        {
            "mode": "FULL",
            "instrument": {
                "id": instrument.pk,
                "ticker": "AAPL",
                "venue": "XNAS",
                "currency": "USD",
                "kind": "STOCK",
                "timezone": "UTC",
            },
            "interval": "1D",
            "requested_from": now - timedelta(days=2),
            "requested_to": now,
            "coverage": "UNKNOWN",
            "facts": (
                {
                    "kind": "fundamental",
                    "field": "market_cap",
                    "availability": "MISSING",
                    "value": None,
                },
            ),
            "selected_indicators": {},
            "algorithm_versions": {},
        }
    )
    run = freeze_inputs(
        job.pk,
        evidence,
        EffectiveRunConfig(
            selected_roles=("technical",),
            routing_version="routing-v1",
            prompt_version="prompt-v1",
            routes={
                "technical": RouteSnapshot(
                    primary="first", temperature=Decimal(0), max_output_tokens=100
                )
            },
        ),
        fence=lambda: None,
    )
    first = InvocationIdentity(
        uuid4(), run.pk, job.pk, "technical", 1, 1, 0, "openai", "controlled-model"
    )
    other_run = InvocationIdentity(
        uuid4(), uuid4(), job.pk, "technical", 1, 1, 0, "openai", "controlled-model"
    )
    for invocation in (first, other_run):
        assert reserve(
            invocation,
            limits=BudgetLimits(Decimal(1), Decimal(2)),
            pricing=Pricing("one", Decimal(10), Decimal(10)),
            max_prompt_tokens=256,
            max_completion_tokens=64,
        )
    settle(
        first.invocation_id, outcome="UNKNOWN", payload=SanitizedPayload("schema", "fact", "safe")
    )
    cancel_path = f"/api/v1/system/jobs/{job.pk}/cancel"
    key = uuid4()
    assert _post(client, cancel_path, {}, key).status_code == 202
    assert _post(client, cancel_path, {}, key).data["status"] == "CANCELLED"
    detail = client.get(accepted.data["status_url"])
    assert detail.data["analysis_run_id"] == str(run.pk)
    assert detail.data["result"] is None
    run_url = f"/api/v1/analysis/runs/{run.pk}"
    read = client.get(run_url)
    assert read.data["report"] is None and read.data["status"] == "CANCELLED"
    snapshot = client.get(run_url + "/snapshot?offset=0&limit=1")
    assert snapshot.data["facts"][0]["ref"] == "fundamental:market_cap"
    assert snapshot.data["facts"][0]["value"] is None
    assert client.get(run_url + "/snapshot?limit=0").status_code == 400
    assert [row["id"] for row in client.get(read.data["usage_url"]).data["results"]] == [
        str(first.invocation_id),
    ]
    first_usage = f"/api/v1/llm/usage/{first.invocation_id}"
    shown = client.get(first_usage)
    assert shown.data["cost_usd"] is None
    assert shown.data["outcome"] == "UNKNOWN"
    assert shown["Cache-Control"] == "no-store"
    CallPayload.objects.filter(usage_id=first.invocation_id).update(
        expires_at=now - timedelta(days=1)
    )
    assert client.get(first_usage).data["payload"] is None
    budget = client.get("/api/v1/llm/budget")
    assert Decimal(budget.data["daily"]["uncertain_usd"]) > 0
    assert Decimal(budget.data["monthly"]["reserved_usd"]) > 0
    assert Decimal(budget.data["daily"]["spent_usd"]) == 0
    listing = client.get(f"/api/v1/system/jobs?type=FULL_ANALYSIS&instrument={instrument.pk}")
    assert [job["id"] for job in listing.data["results"]] == [str(job.pk)]
    config = client.get("/api/v1/analysis/configuration")
    assert config.data["ai"]["status"] == "READY"
    assert b"never-expose-contract-secret" not in config.content


def test_cancellation_requires_csrf_and_excludes_other_job_types(instrument):
    client = APIClient()
    first = _post(
        client,
        "/api/v1/analysis/technical-runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
        },
    )
    cancel = first.data["status_url"] + "/cancel"
    assert _post(client, cancel, {}).status_code == 409
    assert _post(APIClient(enforce_csrf_checks=True), cancel, {}).status_code == 403


def test_configured_route_without_credential_is_unavailable(configured, instrument, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.delenv("OPENAI_API_KEY_PRESENT", raising=False)
    client = APIClient()
    configuration = client.get("/api/v1/analysis/configuration")
    assert configuration.data["ai"]["status"] == "NOT_CONFIGURED"
    result = _post(
        client,
        "/api/v1/analysis/runs",
        {"instrument_id": str(instrument.pk), "interval": "1D", "agents": ["technical"]},
    )
    assert result.status_code == 503
    assert result.data["type"].endswith("llm-not-configured")
    assert not Job.objects.exists()
    assert not Outbox.objects.exists()


@pytest.mark.parametrize("status", [Job.Status.COMPLETED, Job.Status.FAILED])
def test_terminal_cleanup_keeps_job_linked_to_immutable_evidence(configured, instrument, status):
    client = APIClient()
    accepted = _post(
        client,
        "/api/v1/analysis/runs",
        {"instrument_id": str(instrument.pk), "interval": "1D", "agents": ["technical"]},
    )
    assert accepted.status_code == 202
    job_id = accepted.data["job_id"]
    now = timezone.now()
    Job.objects.filter(pk=job_id).update(
        status=status, finished_at=now - timedelta(days=JOB_RETENTION_DAYS + 1)
    )
    Outbox.objects.filter(message_key=job_id).update(published_at=now)
    snapshot = InputSnapshot.objects.create(
        instrument_id=instrument.pk, evidence={}, effective_config={}, content_hash="a" * 64
    )
    run = AIAnalysisRun.objects.create(job_id=job_id, input_snapshot=snapshot)

    assert cleanup_terminal_jobs(now=now) == 0
    assert client.get(accepted.data["status_url"]).data["analysis_run_id"] == str(run.pk)
