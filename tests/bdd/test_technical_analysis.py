from __future__ import annotations

import asyncio
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone
from pytest_bdd import given, scenarios, then, when
from rest_framework.test import APIClient

from jobs.models import Job, Outbox
from jobs.worker import JobWorker
from market_data.models import Candle, Instrument
from messaging.consumer import JobConsumerAdapter
from technical_analysis.models import AnalysisRun, TechnicalAnalysisResult

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.bdd]

scenarios("../features/technical-analysis.feature")


@pytest.fixture
def analysis_context() -> dict[str, object]:
    return {}


def _instrument() -> Instrument:
    ticker = f"T{uuid4().hex[:9].upper()}"
    return Instrument.objects.create(
        ticker=ticker, exchange="XNAS", currency="USD", instrument_type="STOCK", name="BDD instrument"
    )


def _seed_closed_candles(instrument: Instrument, count: int) -> tuple[object, object]:
    now = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    start = now - timedelta(days=count + 2)
    for index in range(count):
        opened = start + timedelta(days=index)
        Candle.objects.create(
            instrument=instrument, interval="1D", open_time=opened,
            close_time=opened + timedelta(days=1), open=Decimal("10"),
            high=Decimal(str(12 + index)), low=Decimal("9"),
            close=Decimal(str(10 + index)), volume=Decimal(100 + index), currency="USD",
            provider="ALPACA", provider_symbol=instrument.ticker, feed="iex", adjustment="raw",
            fetched_at=timezone.now(), is_closed=True,
        )
    return start, start + timedelta(days=count)


@given("UI-16 is open in an isolated application with a registered instrument and seeded closed candles")
def registered_instrument_and_candles(analysis_context: dict[str, object]) -> None:
    instrument = _instrument()
    start, end = _seed_closed_candles(instrument, 3)
    analysis_context.update(instrument=instrument, start=start, end=end, client=APIClient())


@given("a technical run and its snapshot have been persisted")
def prior_run_persisted(analysis_context: dict[str, object]) -> None:
    registered_instrument_and_candles(analysis_context)
    _submit(analysis_context, {"sma": {"period": 2}})
    _execute(analysis_context)
    run = AnalysisRun.objects.get(job_id=analysis_context["job_id"])
    analysis_context["prior_run"] = run
    analysis_context["prior_snapshot_payload"] = analysis_context["client"].get(
        f"/api/v1/analysis/runs/{run.pk}/snapshot"
    ).data


@given("a registered instrument has fewer closed candles than the selected indicator requires")
def insufficient_candles(analysis_context: dict[str, object]) -> None:
    instrument = _instrument()
    start, end = _seed_closed_candles(instrument, 2)
    analysis_context.update(instrument=instrument, start=start, end=end, client=APIClient())


def _submit(context: dict[str, object], indicators: dict[str, dict[str, int]]) -> None:
    response = context["client"].post(
        "/api/v1/analysis/technical-runs",
        {"instrument_id": str(context["instrument"].pk), "interval": "1D",
         "from_date": context["start"].isoformat(), "to_date": context["end"].isoformat(),
         "indicators": indicators},
        format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202, response.data
    context.update(response=response, job_id=response.data["job_id"])


def _execute(context: dict[str, object]) -> None:
    job = Job.objects.get(pk=context["job_id"])
    command = Outbox.objects.get(message_id=job.active_message_id)

    class Delivery:
        headers = command.headers

        def __init__(self) -> None:
            self.acked = False

        async def ack(self) -> None:
            self.acked = True

    delivery = Delivery()
    asyncio.run(JobConsumerAdapter(JobWorker()).handle(command.payload, delivery))
    assert delivery.acked
    context["job"] = Job.objects.get(pk=job.pk)
    context["run"] = AnalysisRun.objects.get(job_id=job.pk)


@when("I select an instrument, interval, history and configured indicators and submit the technical run in UI-16")
def submit_standard_run(analysis_context: dict[str, object]) -> None:
    _submit(analysis_context, {"sma": {"period": 2}})
    _execute(analysis_context)


@when("I change an indicator parameter and submit another run through UI-16")
def submit_changed_run(analysis_context: dict[str, object]) -> None:
    _submit(analysis_context, {"sma": {"period": 3}})
    _execute(analysis_context)


@when("I submit that technical run through UI-16")
def submit_insufficient_run(analysis_context: dict[str, object]) -> None:
    _submit(analysis_context, {"sma": {"period": 3}})
    _execute(analysis_context)


@then("the UI polls the accepted job until its actual terminal state")
def job_reaches_terminal_state(analysis_context: dict[str, object]) -> None:
    response = analysis_context["client"].get(
        f"/api/v1/system/jobs/{analysis_context['job_id']}"
    )
    assert response.status_code == 200
    assert response.data["status"] == Job.Status.COMPLETED


@then("the persisted analysis run and immutable input snapshot are reachable by their API references")
def run_and_snapshot_reachable(analysis_context: dict[str, object]) -> None:
    run = analysis_context["run"]
    response = analysis_context["client"].get(f"/api/v1/analysis/runs/{run.pk}")
    snapshot = analysis_context["client"].get(f"/api/v1/analysis/runs/{run.pk}/snapshot")
    assert response.status_code == snapshot.status_code == 200
    assert response.data["snapshot_id"] == snapshot.data["id"]
    assert snapshot.data["content_hash"]


@then("each available value includes its effective parameters, unit, timestamp, algorithm version and evidence")
def results_have_provenance(analysis_context: dict[str, object]) -> None:
    run = analysis_context["client"].get(
        f"/api/v1/analysis/runs/{analysis_context['run'].pk}"
    ).data
    result = run["results"][0]
    assert result["status"] == "available"
    assert result["parameters"] == {"period": 2}
    assert result["unit"] and result["algorithm_version"]
    assert result["values"][-1].get("timestamp")
    assert result["evidence_refs"]


@then("the second run has a different run and snapshot identity")
def identities_differ(analysis_context: dict[str, object]) -> None:
    first, second = analysis_context["prior_run"], analysis_context["run"]
    assert first.pk != second.pk
    assert first.input_snapshot_id != second.input_snapshot_id


@then("the first snapshot identity and complete payload remain unchanged")
def prior_snapshot_unchanged(analysis_context: dict[str, object]) -> None:
    first = analysis_context["prior_run"]
    before = analysis_context["prior_snapshot_payload"]
    after = analysis_context["client"].get(
        f"/api/v1/analysis/runs/{first.pk}/snapshot"
    ).data
    assert after == before
    assert str(first.input_snapshot_id) == before["id"]


@then("the persisted run exposes the typed INSUFFICIENT_DATA state")
def run_is_insufficient(analysis_context: dict[str, object]) -> None:
    assert analysis_context["run"].status == AnalysisRun.Status.INSUFFICIENT_DATA


@then('unavailable indicator values are explicitly marked insufficient_data')
def result_is_explicitly_unavailable(analysis_context: dict[str, object]) -> None:
    result = TechnicalAnalysisResult.objects.get(analysis_run=analysis_context["run"])
    assert result.status == "insufficient_data"
    assert result.values == []


@then("the UI displays the limitation without rendering numeric placeholder values")
def no_placeholder_values(analysis_context: dict[str, object]) -> None:
    run = analysis_context["client"].get(
        f"/api/v1/analysis/runs/{analysis_context['run'].pk}"
    ).data
    assert run["status"] == "INSUFFICIENT_DATA"
    assert all(not result["values"] for result in run["results"])
