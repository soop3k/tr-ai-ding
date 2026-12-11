from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from django.utils import timezone
from pytest_bdd import given, parsers, scenarios, then, when
from rest_framework.test import APIClient

from analysis.models import ReportEffect
from jobs.models import Job, Outbox
from jobs.worker import JobWorker
from llm.configuration import RouterConfig
from llm.models import Usage
from llm.router import ModelResponse
from market_data.models import Candle, Instrument
from messaging.consumer import JobConsumerAdapter

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.bdd]

scenarios("../features/ai-analysis.feature")


@dataclass
class Analysis:
    client: APIClient
    instrument: Instrument
    start: datetime
    end: datetime
    status_url: str = ""
    calls: list[str] = field(default_factory=list)

    def inputs(self) -> dict[str, object]:
        return {
            "instrument_id": str(self.instrument.pk),
            "interval": "1D",
            "from_date": self.start.isoformat(),
            "to_date": self.end.isoformat(),
            "indicators": {"sma": {"period": 2}},
        }


@given("a registered instrument with usable closing prices", target_fixture="analysis")
def prices() -> Analysis:
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    now = timezone.now()
    end = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = end - timedelta(days=3)
    for index in range(3):
        opening = start + timedelta(days=index)
        Candle.objects.create(
            instrument=instrument,
            interval="1D",
            open_time=opening,
            close_time=opening + timedelta(days=1),
            open=10,
            high=12 + index,
            low=9,
            close=10 + index,
            volume=100,
            currency="USD",
            provider="ALPACA",
            provider_symbol=instrument.ticker,
            feed="iex",
            adjustment="raw",
            fetched_at=now,
            is_closed=True,
        )
    return Analysis(APIClient(), instrument, start, end)


def _configure(analysis, settings, monkeypatch, *, limit="1"):
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "true")
    monkeypatch.setenv("OPENAI_API_KEY", "bdd-transport-only")
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {}
    settings.LLM_ROUTER_CONFIG = RouterConfig.model_validate(
        {
            "version": "bdd",
            "daily_usd": limit,
            "monthly_usd": "1",
            "default_route": "stub",
            "routes": {
                "stub": {
                    "provider": "openai",
                    "model": "bdd-fixture",
                    "pricing_version": "bdd-v1",
                    "input_usd_per_million": "1",
                    "output_usd_per_million": "1",
                    "max_prompt_tokens": 32768,
                }
            },
        }
    )

    def complete(route, messages, credential, temperature, max_output_tokens):
        prompt = "\n".join(message["content"] for message in messages)
        assert "supplied schema and role technical." in prompt
        analysis.calls.append("technical")
        return ModelResponse(
            text=json.dumps(
                {
                    "schema_version": "1",
                    "role": "technical",
                    "summary": "Reviewed captured prices.",
                    "observations": [
                        {"text": "Used the moving average.", "evidence_refs": ["technical:sma"]}
                    ],
                }
            ),
            model=route.model,
            prompt_tokens=42,
            completion_tokens=12,
        )

    monkeypatch.setattr("llm.litellm_transport.call_model", complete)


@given("a model route whose spending cap cannot cover one call")
def capped(analysis, settings, monkeypatch):
    _configure(analysis, settings, monkeypatch, limit="0.000001")


@given("a model route that returns a valid technical observation")
def technical_only(analysis, settings, monkeypatch):
    _configure(analysis, settings, monkeypatch)


def _submit_and_process(analysis, path, body) -> str:
    accepted = analysis.client.post(path, body, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    assert accepted.status_code == 202, accepted.data
    job = Job.objects.get(pk=accepted.data["job_id"])
    command = Outbox.objects.get(message_id=job.active_message_id)

    class Delivery:
        headers = command.headers
        acked = False

        async def ack(self) -> None:
            self.acked = True

    delivery = Delivery()
    asyncio.run(JobConsumerAdapter(JobWorker()).handle(command.payload, delivery))
    assert delivery.acked
    return accepted.data["status_url"]


@when(
    parsers.parse(
        "I submit and process a full analysis request for the following roles: {selection}"
    )
)
def run_analysis(analysis, selection):
    analysis.status_url = _submit_and_process(
        analysis,
        "/api/v1/analysis/runs",
        {**analysis.inputs(), "agents": selection.split(" and ")},
    )


@then(parsers.parse('the job fails with "{code}" without publishing a report'))
def failed_without_report(analysis, code):
    job = analysis.client.get(analysis.status_url).data
    assert job["status"] == "FAILED", job
    assert job["error_code"] == code
    assert job["result"] is None
    assert not ReportEffect.objects.exists()


@then("no model call is made or charged")
def no_call(analysis):
    assert analysis.calls == []
    assert not Usage.objects.exists()


@then("a manual technical analysis still completes for that instrument")
def python_completes(analysis):
    status_url = _submit_and_process(analysis, "/api/v1/analysis/technical-runs", analysis.inputs())
    job = analysis.client.get(status_url).data
    assert job["status"] == "COMPLETED", job
    assert job["result"]["outcome"] == "COMPLETED"
    no_call(analysis)


@then("the completed report identifies the technical-only scope")
def subset_report(analysis):
    job = analysis.client.get(analysis.status_url).data
    assert job["status"] == "COMPLETED", job
    report = analysis.client.get(f"/api/v1/analysis/runs/{job['analysis_run_id']}").data["report"]
    assert report["scope"] == "EXPLICIT_SUBSET"
    assert report["selected_roles"] == ["technical"]
    assert analysis.calls == ["technical"]


@when("I submit and process an analysis with only an unusable pivot")
def unusable_pivot(analysis):
    instrument = analysis.instrument
    Candle.objects.filter(instrument=instrument).delete()
    analysis.start = analysis.end - timedelta(days=6)
    for index, high in enumerate((12, 13, 17, 15, 15, 31)):
        opening = analysis.start + timedelta(days=index)
        Candle.objects.create(
            instrument=instrument,
            interval="1D",
            open_time=opening,
            close_time=opening + timedelta(days=1),
            open=10,
            high=high,
            low=9,
            close=30 if index == 5 else 11,
            volume=100,
            currency="USD",
            provider="ALPACA",
            provider_symbol=instrument.ticker,
            feed="iex",
            adjustment="raw",
            fetched_at=timezone.now(),
            is_closed=True,
        )
    analysis.status_url = _submit_and_process(
        analysis,
        "/api/v1/analysis/runs",
        {
            **analysis.inputs(),
            "agents": ["technical"],
            "indicators": {"support_resistance": {"lookback": 50}},
        },
    )


@then("the job completes with insufficient data and no model usage")
def insufficient_evidence(analysis):
    job = analysis.client.get(analysis.status_url).data
    assert job["status"] == "COMPLETED", job
    assert job["result"]["outcome"] == "INSUFFICIENT_DATA"
    assert not ReportEffect.objects.exists()
    no_call(analysis)
