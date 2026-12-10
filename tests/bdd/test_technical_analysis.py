from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from django.utils import timezone
from pytest_bdd import given, parsers, scenarios, then, when
from rest_framework.test import APIClient

from jobs.models import Job, Outbox
from jobs.worker import JobWorker
from market_data.models import Candle, Instrument
from messaging.consumer import JobConsumerAdapter

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.bdd]

scenarios("../features/technical-analysis.feature")


@dataclass(frozen=True)
class CompletedRun:
    run_url: str
    run_id: str
    run_bytes: bytes
    snapshot_url: str
    snapshot_id: str
    snapshot_bytes: bytes


@dataclass
class AnalysisContext:
    instrument: Instrument
    start: datetime
    end: datetime
    client: APIClient
    current: CompletedRun | None = None
    prior: CompletedRun | None = None


@given(
    parsers.parse("a registered instrument with {count:d} closed candles"),
    target_fixture="analysis",
)
def registered_instrument(count: int) -> AnalysisContext:
    ticker = f"T{uuid4().hex[:9].upper()}"
    instrument = Instrument.objects.create(
        ticker=ticker, exchange="XNAS", currency="USD", instrument_type="STOCK", name="BDD instrument"
    )
    now = timezone.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start = today - timedelta(days=count + 2)
    for index in range(count):
        opened = start + timedelta(days=index)
        Candle.objects.create(
            instrument=instrument,
            interval="1D",
            open_time=opened,
            close_time=opened + timedelta(days=1),
            open=10,
            high=12 + index,
            low=9,
            close=10 + index,
            volume=100 + index,
            currency="USD",
            provider="ALPACA",
            provider_symbol=instrument.ticker,
            feed="iex",
            adjustment="raw",
            fetched_at=now,
            is_closed=True,
        )
    return AnalysisContext(instrument, start, start + timedelta(days=count), APIClient())


def _complete(analysis: AnalysisContext, period: int) -> CompletedRun:
    accepted = analysis.client.post(
        "/api/v1/analysis/technical-runs",
        {
            "instrument_id": str(analysis.instrument.pk),
            "interval": "1D",
            "from_date": analysis.start.isoformat(),
            "to_date": analysis.end.isoformat(),
            "indicators": {"sma": {"period": period}},
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert accepted.status_code == 202, accepted.data
    job_id = accepted.data["job_id"]
    job_url = f"/api/v1/system/jobs/{job_id}"
    queued = analysis.client.get(job_url)
    assert queued.status_code == 200 and queued.data["status"] == Job.Status.PENDING

    # Deliver the real outbox message through the application adapter. The
    # Playwright suite exercises the separate broker and browser boundaries.
    job = Job.objects.get(pk=job_id)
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

    completed = analysis.client.get(job_url)
    assert completed.status_code == 200
    assert completed.data["status"] == Job.Status.COMPLETED, completed.data
    refs = completed.data["result"]
    result = analysis.client.get(refs["result_url"])
    snapshot = analysis.client.get(refs["snapshot_url"])
    assert result.status_code == snapshot.status_code == 200
    assert result.data["job_id"] == job_id
    assert result.data["status"] == refs["outcome"]
    return CompletedRun(
        refs["result_url"],
        refs["analysis_run_id"],
        result.content,
        refs["snapshot_url"],
        refs["snapshot_id"],
        snapshot.content,
    )


@given(parsers.parse("a completed SMA run with period {period:d}"))
def prior_run(analysis: AnalysisContext, period: int) -> None:
    analysis.prior = _complete(analysis, period)
    assert analysis.client.get(analysis.prior.run_url).data["status"] == "COMPLETED"


@when(parsers.parse("I submit a manual SMA run with period {period:d}"))
def submit_run(analysis: AnalysisContext, period: int) -> None:
    analysis.current = _complete(analysis, period)


@then("the job completes with readable result and snapshot references")
def run_and_snapshot_reachable(analysis: AnalysisContext) -> None:
    run = analysis.current
    assert run is not None
    result = analysis.client.get(run.run_url).data
    snapshot = analysis.client.get(run.snapshot_url).data
    assert result["id"] == run.run_id
    assert result["snapshot_id"] == snapshot["id"] == run.snapshot_id
    assert snapshot["total"] == 3
    assert snapshot["content_hash"]


@then("the result exposes the SMA value with its parameters, unit, timestamp, version and evidence")
def results_have_provenance(analysis: AnalysisContext) -> None:
    run = analysis.current
    assert run is not None
    (result,) = analysis.client.get(run.run_url).data["results"]
    assert result["status"] == "available"
    assert result["parameters"] == {"period": 2}
    assert result["unit"] == "price"
    assert result["algorithm_version"]
    assert result["values"][-1]["value"] == "11.5"
    assert result["values"][-1]["timestamp"]
    assert result["evidence_refs"][0]["snapshot_id"] == run.snapshot_id


@then("the second run has a different run and snapshot identity")
def identities_differ(analysis: AnalysisContext) -> None:
    first, second = analysis.prior, analysis.current
    assert first is not None and second is not None
    assert first.run_id != second.run_id
    assert first.snapshot_id != second.snapshot_id
    snapshot = analysis.client.get(second.snapshot_url).data
    assert snapshot["indicators"] == {"sma": {"period": 3}}


@then("the first result and snapshot payloads remain byte-for-byte unchanged")
def prior_payloads_unchanged(analysis: AnalysisContext) -> None:
    first = analysis.prior
    assert first is not None
    run = analysis.client.get(first.run_url)
    snapshot = analysis.client.get(first.snapshot_url)
    assert run.status_code == snapshot.status_code == 200
    assert run.content == first.run_bytes
    assert snapshot.content == first.snapshot_bytes


@then("the job completes and its result is INSUFFICIENT_DATA with no invented values")
def insufficient_result(analysis: AnalysisContext) -> None:
    run = analysis.current
    assert run is not None
    payload = analysis.client.get(run.run_url).data
    assert payload["status"] == "INSUFFICIENT_DATA"
    (result,) = payload["results"]
    assert result["status"] == "insufficient_data"
    assert result["values"] == []
