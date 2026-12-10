from __future__ import annotations

import asyncio
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone
from faststream.kafka import KafkaBroker
from rest_framework.test import APIClient

from jobs.maintenance import reap_expired_leases
from jobs.models import Inbox, Job, Outbox
from jobs.worker import JobWorker
from market_data.models import Candle, Instrument
from messaging.consumer import JobConsumerAdapter, register_job_consumer
from messaging.outbox import OutboxPublisherAdapter
from technical_analysis.models import AnalysisRun, TechnicalAnalysisResult

pytestmark = pytest.mark.integration


def _queued_run():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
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
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "from_date": (now - timedelta(days=3)).isoformat(),
            "to_date": now.isoformat(),
            "indicators": {"sma": {"period": 2}},
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    job = Job.objects.get(pk=response.data["job_id"])
    return response, job, Outbox.objects.get(message_id=job.active_message_id)


class _Delivery:
    def __init__(self, command):
        self.headers = command.headers
        self.acked = False

    async def ack(self):
        self.acked = True


def test_manual_run_executes_flow_and_reads_immutable_snapshot(infrastructure, monkeypatch):
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    response, job, command = _queued_run()

    async def execute():
        broker = KafkaBroker(infrastructure["kafka"])
        register_job_consumer(broker, JobWorker(worker_id="technical-integration"))
        async with broker:
            await broker.start()
            assert await OutboxPublisherAdapter(broker).publish_once() == 1
            async with asyncio.timeout(30):
                while True:
                    await job.arefresh_from_db()
                    if job.status not in {Job.Status.PENDING, Job.Status.RUNNING}:
                        break
                    await asyncio.sleep(0.1)

    asyncio.run(execute())
    assert job.status == Job.Status.COMPLETED, job.error_code
    assert Inbox.objects.get(message_id=command.message_id).outcome == Inbox.Outcome.COMPLETED
    run = AnalysisRun.objects.get(job=job)
    assert run.status == AnalysisRun.Status.COMPLETED
    assert TechnicalAnalysisResult.objects.get(analysis_run=run).values[-1]["value"] == "11.5"
    client = APIClient()
    job_detail = client.get(response.data["status_url"])
    assert job_detail.data["result"] == {
        "outcome": "COMPLETED",
        "analysis_run_id": str(run.pk),
        "snapshot_id": str(run.input_snapshot_id),
        "result_url": f"/api/v1/analysis/runs/{run.pk}",
        "snapshot_url": f"/api/v1/analysis/runs/{run.pk}/snapshot",
    }
    assert client.get(job.result["result_url"]).data["status"] == "COMPLETED"
    read = client.get(f"{job.result['snapshot_url']}?offset=1&limit=1")
    assert read.status_code == 200 and len(read.data["candles"]) == 1
    assert read.data["total"] == 3
    assert len(read.data["provenance"]["routes"]) == 1
    route = read.data["provenance"]["routes"][0]
    assert route["feed"] == "iex"
    assert route["adapter_version"] == "alpaca-fixture-v1"
    assert route["delayed"] is True
    assert route["open_time"] == read.data["candles"][0]["open_time"]
    assert read.data["content_hash"] == run.input_snapshot.content_hash


def test_manual_run_rejects_oversized_input_without_partial_results(monkeypatch):
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    monkeypatch.setattr("technical_analysis.application.MAX_INPUT_CANDLES", 2)
    response, job, command = _queued_run()
    delivery = _Delivery(command)
    asyncio.run(JobConsumerAdapter(JobWorker()).handle(command.payload, delivery))

    assert delivery.acked
    job_detail = APIClient().get(response.data["status_url"]).data
    assert job_detail["status"] == Job.Status.FAILED
    assert job_detail["error_code"] == "TECHNICAL_INPUT_LIMIT_EXCEEDED"
    assert "shorter" in job_detail["error_message"]
    assert job_detail["attempt_count"] == 1
    assert job_detail["result"] is None
    assert not AnalysisRun.objects.filter(job=job).exists()


@pytest.mark.parametrize("flow_failed", [False, True])
def test_claim_loss_does_not_ack_before_durable_resolution(monkeypatch, flow_failed):
    _, job, command = _queued_run()

    async def expire_claim(job_id, **_kwargs):
        await Job.objects.filter(pk=job_id).aupdate(lease_until=timezone.now())
        if flow_failed:
            raise RuntimeError("flow failed after losing the job lease")
        return {}

    monkeypatch.setattr("technical_analysis.flow.execute_technical_flow", expire_claim)
    delivery = _Delivery(command)
    adapter = JobConsumerAdapter(JobWorker())
    asyncio.run(adapter.handle(command.payload, delivery))
    assert not delivery.acked
    assert not Inbox.objects.filter(message_id=command.message_id).exists()

    assert reap_expired_leases() == 1
    job.refresh_from_db()
    assert job.status == Job.Status.INTERRUPTED
    asyncio.run(adapter.handle(command.payload, delivery))
    assert delivery.acked
