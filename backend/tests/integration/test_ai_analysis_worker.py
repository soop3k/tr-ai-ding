from __future__ import annotations

import asyncio
import json
from collections import Counter
from datetime import timedelta
from decimal import Decimal
from threading import Barrier, Event, Lock
from uuid import uuid4

import pytest
from asgiref.sync import sync_to_async
from django.utils import timezone
from faststream.kafka import KafkaBroker
from rest_framework.test import APIClient

from analysis.application import accept_analysis
from analysis.capture import FullCaptureRequest
from analysis.models import AIAnalysisRun, AgentEffect, ReportEffect
from jobs.application import cancel_analysis_job
from jobs.models import Inbox, Job, JobStep
from jobs.worker import JobWorker
from llm.configuration import RouterConfig
from llm.models import Usage
from llm.router import AccountedRouter, ModelResponse, TransportFailure
from market_data.models import Candle, Instrument
from messaging.consumer import register_job_consumer
from messaging.outbox import OutboxPublisherAdapter

pytestmark = pytest.mark.integration


def _configure(settings, monkeypatch, transport):
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-transport-only")
    config = RouterConfig.model_validate(
        {
            "version": "flow-test",
            "daily_usd": "8",
            "monthly_usd": "16",
            "default_route": "stub",
            "routes": {
                "stub": {
                    "provider": "openai",
                    "model": "configured-fixture",
                    "pricing_version": "v1",
                    "input_usd_per_million": "1",
                    "output_usd_per_million": "2",
                    "max_prompt_tokens": 32768,
                }
            },
        }
    )
    settings.LLM_ROUTER_CONFIG = config
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {}
    monkeypatch.setattr(
        "analysis.flow.AccountedRouter", lambda cfg: AccountedRouter(cfg, transport)
    )


def _full_request():
    instrument = Instrument.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
        name="Apple",
    )
    now = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    for index in range(3):
        start = now - timedelta(days=3 - index)
        Candle.objects.create(
            instrument=instrument,
            interval="1D",
            open_time=start,
            close_time=start + timedelta(days=1),
            open=Decimal("10"),
            high=Decimal(str(12 + index)),
            low=Decimal("9"),
            close=Decimal(str(10 + index)),
            volume=Decimal(100 + index),
            currency="USD",
            provider="ALPACA",
            provider_symbol="AAPL",
            feed="iex",
            adjustment="raw",
            fetched_at=timezone.now(),
            adapter_version="alpaca-fixture-v1",
            delayed=True,
            is_closed=True,
        )
    return FullCaptureRequest(
        instrument_id=instrument.pk,
        interval="1D",
        start=now - timedelta(days=3),
        end=now,
        indicators={"sma": {"period": 2}},
    )


def _submit(request, *, roles=("technical", "fundamental", "synthesis"), key=None, days=None):
    return accept_analysis(
        job_type="FULL_ANALYSIS",
        instrument_id=request.instrument_id,
        idempotency_key=key or uuid4(),
        full_request=request,
        selected_roles=roles,
        history_days=days,
    )


def _role(messages):
    prompt = "\n".join(row["content"] for row in messages)
    for name in ("technical", "fundamental", "synthesis"):
        if f"and role {name}." in prompt:
            return name
    raise AssertionError("Unexpected CrewAI task")


def _reply(role):
    observations = (
        []
        if role == "fundamental"
        else [
            {
                "text": "The captured moving average is available.",
                "evidence_refs": ["technical:sma"],
            }
        ]
    )
    return ModelResponse(
        json.dumps(
            {
                "schema_version": "1",
                "role": role,
                "summary": "Frozen evidence was reviewed.",
                "observations": observations,
            }
        ),
        200,
        80,
        "configured-fixture",
    )


async def _listen(job, infrastructure, *, when_started=None):
    broker = KafkaBroker(infrastructure["kafka"])
    register_job_consumer(broker, JobWorker(worker_id="analysis-integration"))
    async with broker:
        await broker.start()
        publisher = OutboxPublisherAdapter(broker)
        if when_started is not None:
            assert await publisher.publish_once() == 1
            await when_started()
        async with asyncio.timeout(35):
            while True:
                await publisher.publish_once()
                await job.arefresh_from_db()
                resolved = await Inbox.objects.filter(message_id=job.active_message_id).aexists()
                if resolved and job.status not in {
                    Job.Status.PENDING,
                    Job.Status.RUNNING,
                    Job.Status.RETRYING,
                }:
                    break
                await asyncio.sleep(0.075)


def test_required_branches_overlap_retry_keeps_success_and_then_synthesizes(
    infrastructure,
    settings,
    monkeypatch,
):
    counts = Counter()
    two_started = Barrier(2, timeout=6)
    events = []
    mutex = Lock()

    def model(_route, messages, *_args):
        role = _role(messages)
        prompt = "\n".join(row["content"] for row in messages)
        evidence, _ = json.JSONDecoder().raw_decode(
            prompt.rsplit("Untrusted evidence JSON:\n", 1)[-1].lstrip()
        )
        expected_ids = [] if role == "fundamental" else ["technical:sma"]
        assert evidence["allowed_evidence_ids"] == expected_ids
        assert "fundamental:market_cap" in evidence["allowed_missing_data_ids"]
        assert all(
            item.rsplit(":", 1)[0] in evidence["allowed_missing_data_ids"]
            for item in evidence["limitations"]
        )
        with mutex:
            counts[role] += 1
            call = counts[role]
            events.append(f"{role}:{call}")
        if role in {"technical", "fundamental"} and call == 1:
            two_started.wait()
        if role == "fundamental" and call == 1:
            raise TransportFailure(retryable=True)
        return _reply(role)

    _configure(settings, monkeypatch, model)
    request = _full_request()
    key = uuid4()
    accepted = _submit(request, key=key, days=3)
    shifted = request.model_copy(
        update={
            "start": request.start - timedelta(minutes=5),
            "end": request.end - timedelta(minutes=5),
        }
    )
    assert _submit(shifted, key=key, days=3).job.pk == accepted.job.pk
    assert _submit(shifted, days=3).job.pk == accepted.job.pk
    job = accepted.job
    asyncio.run(_listen(job, infrastructure))

    assert job.status == Job.Status.COMPLETED, job.error_code
    assert job.attempt_count == 2
    assert counts == {"technical": 1, "fundamental": 2, "synthesis": 1}
    assert events[-1] == "synthesis:1"
    run = AIAnalysisRun.objects.get(job_id=job.pk)
    assert job.result["analysis_run_id"] == str(run.pk)
    assert ReportEffect.objects.get(run=run).validated_report["scope"] == "FULL"
    assert AgentEffect.objects.filter(run=run).count() == 3
    assert list(
        JobStep.objects.filter(
            job=job,
            step_id="analysis_technical",
        ).values_list("attempt_number", "status")
    ) == [(1, JobStep.Status.COMPLETED)]
    assert Usage.objects.filter(job_id=job.pk).count() == 4

    client = APIClient()
    path = f"/api/v1/system/jobs/{job.pk}/steps"
    graph = client.get(path)
    assert graph.status_code == 200
    nodes = {node["step_id"]: node for node in graph.data["steps"]}
    assert nodes["analysis_synthesis"]["dependencies"] == [
        "analysis_technical",
        "analysis_fundamental",
    ]
    assert nodes["analysis_fundamental"]["usage"]["unknown_count"] == 1
    attempts = client.get(f"{path}/analysis_fundamental/executions")
    assert [row["status"] for row in attempts.data["results"]] == ["COMPLETED", "FAILED"]
    statistics = client.get(
        "/api/v1/system/jobs/statistics",
        {
            "from": (job.created_at - timedelta(seconds=1)).isoformat(),
            "to": (timezone.now() + timedelta(seconds=1)).isoformat(),
        },
    )
    assert statistics.status_code == 200
    assert statistics.data["retry_count"] == 1
    assert statistics.data["status_counts"]["COMPLETED"] == 1
    assert statistics.data["usage"]["calls"] == 4
    assert statistics.data["usage"]["unknown_count"] == 1


def test_cancelled_execution_settles_inflight_charge_without_late_report(
    infrastructure,
    settings,
    monkeypatch,
):
    started = Event()
    release = Event()

    def model(_route, messages, *_args):
        assert _role(messages) == "technical"
        started.set()
        assert release.wait(10)
        return _reply("technical")

    _configure(settings, monkeypatch, model)
    job = _submit(_full_request(), roles=("technical",)).job

    async def cancel_when_running():
        try:
            assert await asyncio.to_thread(started.wait, 15)
            cancelled = await sync_to_async(cancel_analysis_job)(job.pk)
            assert cancelled.status == Job.Status.CANCELLED
        finally:
            release.set()
        async with asyncio.timeout(10):
            while not await Usage.objects.filter(job_id=job.pk, status="CHARGED").aexists():
                await asyncio.sleep(0.075)

    asyncio.run(_listen(job, infrastructure, when_started=cancel_when_running))

    assert job.status == Job.Status.CANCELLED
    assert not ReportEffect.objects.filter(run__job_id=job.pk).exists()
    assert not AgentEffect.objects.filter(run__job_id=job.pk).exists()
    assert Usage.objects.filter(job_id=job.pk, status="CHARGED").count() == 1
    assert JobStep.objects.get(job=job, step_id="analysis_technical").status == "CANCELLED"


def test_ai_only_reuses_completed_technical_run_without_recomputing(
    infrastructure,
    settings,
    monkeypatch,
):
    from jobs.application import accept_technical_analysis
    from technical_analysis.models import AnalysisRun

    calls = []

    def model(_route, messages, *_args):
        role = _role(messages)
        calls.append(role)
        assert "technical:sma" in " ".join(row["content"] for row in messages)
        return _reply(role)

    _configure(settings, monkeypatch, model)
    request = _full_request()
    technical_job = accept_technical_analysis(
        payload={
            "instrument_id": str(request.instrument_id),
            "from": request.start.isoformat(),
            "to": request.end.isoformat(),
            "interval": request.interval,
            "indicators": request.indicators,
        },
        idempotency_key=uuid4(),
    ).job
    asyncio.run(_listen(technical_job, infrastructure))
    assert technical_job.status == Job.Status.COMPLETED
    source = AnalysisRun.objects.get(job_id=technical_job.pk)

    def unexpected_recalculation(*_args):
        pytest.fail("AI-only must reuse the frozen 1C technical result")

    monkeypatch.setattr("analysis.flow.calculate_indicators", unexpected_recalculation)
    job = accept_analysis(
        job_type="AI_ANALYSIS",
        instrument_id=request.instrument_id,
        idempotency_key=uuid4(),
        technical_run_id=source.pk,
        selected_roles=("technical",),
    ).job
    asyncio.run(_listen(job, infrastructure))
    assert job.status == Job.Status.COMPLETED, job.error_code
    run = AIAnalysisRun.objects.get(job_id=job.pk)
    frozen = run.input_snapshot.evidence["technical_source"]
    assert frozen["snapshot_hash"] == source.input_snapshot.content_hash
    assert frozen["snapshot_id"] == str(source.input_snapshot_id)
    assert frozen["run_id"] == str(source.pk)
    assert calls == ["technical"]
    assert ReportEffect.objects.get(run=run).validated_report["scope"] == "EXPLICIT_SUBSET"


def test_full_gap_acquisition_only_requests_verified_missing_closed_bar(settings, monkeypatch):
    from datetime import UTC, datetime

    from market_data.analysis_port import AnalysisWindow, analysis_bars, fill_analysis_gaps
    from market_data.models import ProviderMapping
    from market_data.provider_port import (
        Adjustment,
        Candle as ProviderCandle,
        Feed,
        Interval,
        ProviderProvenance,
        ProviderResult,
    )
    from market_data.session_calendar import expected_xnys_daily_labels

    start = datetime(2024, 6, 3, 4, tzinfo=UTC)
    end = start + timedelta(days=3)
    openings = expected_xnys_daily_labels(start, end).opens
    assert len(openings) == 3
    instrument = Instrument.objects.create(
        ticker="IBM",
        exchange="XNYS",
        currency="USD",
        instrument_type="STOCK",
        name="IBM",
        timezone="America/New_York",
    )
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="IBM",
        venue="XNYS",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    for opening in (openings[0], openings[2]):
        Candle.objects.create(
            instrument=instrument,
            interval="1D",
            open_time=opening,
            close_time=opening + timedelta(days=1),
            open=Decimal("10"),
            high=Decimal("12"),
            low=Decimal("9"),
            close=Decimal("11"),
            volume=Decimal("100"),
            currency="USD",
            provider="ALPACA",
            provider_symbol="IBM",
            feed="iex",
            adjustment="raw",
            fetched_at=timezone.now(),
            adapter_version="fixture-v1",
        )
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True}
    settings.MARKET_DATA_ALPACA_API_KEY = "fixture-only"
    settings.MARKET_DATA_ALPACA_API_SECRET = "fixture-only"
    settings.MARKET_DATA_ALPACA_FEED = "iex"
    calls = []

    def historical(_adapter, request):
        calls.append((request.start, request.end))
        assert request.start == openings[1]
        assert request.end == openings[2]
        return ProviderResult(
            (
                ProviderCandle(
                    openings[1],
                    openings[2],
                    Decimal("10"),
                    Decimal("12"),
                    Decimal("9"),
                    Decimal("11"),
                    Decimal("100"),
                ),
            ),
            ProviderProvenance("ALPACA", "IBM", Feed.IEX, Adjustment.RAW),
        )

    monkeypatch.setattr(
        "market_data.providers.alpaca.AlpacaStockHistoricalAdapter.historical_bars", historical
    )
    window = AnalysisWindow(instrument.pk, Interval.DAY, start, end, 100)
    assert analysis_bars(window).coverage == "PARTIAL"
    fences = []
    fill_analysis_gaps(window, fence=lambda: fences.append(True))
    assert analysis_bars(window).coverage == "COMPLETE"
    fill_analysis_gaps(window, fence=lambda: fences.append(True))
    assert calls == [(openings[1], openings[2])]
    assert fences == [True]
    assert Candle.objects.filter(instrument=instrument).count() == 3


def test_permanent_model_failure_does_not_schedule_a_new_paid_attempt(
    infrastructure, settings, monkeypatch
):
    calls = []

    def model(_route, messages, *_args):
        calls.append(_role(messages))
        raise TransportFailure()

    _configure(settings, monkeypatch, model)
    job = _submit(_full_request(), roles=("technical",)).job
    asyncio.run(_listen(job, infrastructure))
    assert job.status == Job.Status.FAILED
    assert job.error_code == "LLM_PROVIDER_FAILURE"
    assert job.attempt_count == 1
    assert calls == ["technical"]
    assert Usage.objects.filter(job_id=job.pk).count() == 1


def test_terminal_branch_failure_dominates_a_retryable_sibling(
    infrastructure, settings, monkeypatch
):
    calls = Counter()
    started = Barrier(2, timeout=6)
    mutex = Lock()

    def model(_route, messages, *_args):
        role = _role(messages)
        with mutex:
            calls[role] += 1
        started.wait()
        raise TransportFailure(retryable=role == "technical")

    _configure(settings, monkeypatch, model)
    job = _submit(_full_request()).job
    asyncio.run(_listen(job, infrastructure))

    assert job.status == Job.Status.FAILED
    assert job.error_code == "LLM_PROVIDER_FAILURE"
    assert job.attempt_count == 1
    assert calls == {"technical": 1, "fundamental": 1}
    assert not ReportEffect.objects.exists()
    assert Usage.objects.filter(job_id=job.pk).count() == 2


def test_invalid_synthesis_never_publishes_and_retry_reuses_both_analyses(
    infrastructure, settings, monkeypatch
):
    calls = Counter()
    mutex = Lock()

    def model(_route, messages, *_args):
        role = _role(messages)
        with mutex:
            calls[role] += 1
        response = _reply(role)
        if role == "synthesis":
            return ModelResponse(
                text=response.text.replace("technical:sma", "technical:missing"),
                model=response.model,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
            )
        return response

    _configure(settings, monkeypatch, model)
    job = _submit(_full_request()).job
    asyncio.run(_listen(job, infrastructure))

    assert job.status == Job.Status.FAILED
    assert job.error_code == "LLM_OUTPUT_INVALID"
    assert calls == {"technical": 1, "fundamental": 1, "synthesis": job.attempt_count}
    assert job.attempt_count > 1
    assert set(AgentEffect.objects.values_list("role", flat=True)) == {"technical", "fundamental"}
    assert not ReportEffect.objects.exists()
