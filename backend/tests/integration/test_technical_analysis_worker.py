from __future__ import annotations

import asyncio
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from jobs.models import Job, Outbox
from jobs.worker import JobWorker
from market_data.models import Candle, Instrument
from messaging.consumer import JobConsumerAdapter
from technical_analysis.models import AnalysisRun, TechnicalAnalysisResult

pytestmark = pytest.mark.integration


def test_manual_run_executes_flow_and_reads_immutable_snapshot():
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
    command = Outbox.objects.get(message_id=job.active_message_id)

    class Delivery:
        headers = command.headers

        def __init__(self):
            self.acked = False

        async def ack(self):
            self.acked = True

    delivery = Delivery()
    asyncio.run(JobConsumerAdapter(JobWorker()).handle(command.payload, delivery))
    assert delivery.acked
    run = AnalysisRun.objects.get(job=job)
    snapshot = run.input_snapshot
    saved_hash, saved_candles = snapshot.content_hash, snapshot.candles
    assert run.status == AnalysisRun.Status.COMPLETED
    assert TechnicalAnalysisResult.objects.get(analysis_run=run).values[-1]["value"] == "11.5"
    assert APIClient().get(f"/api/v1/analysis/runs/{run.pk}").data["status"] == "COMPLETED"
    read = APIClient().get(f"/api/v1/analysis/runs/{run.pk}/snapshot?offset=1&limit=1")
    assert read.status_code == 200 and len(read.data["candles"]) == 1
    assert read.data["total"] == 3
    assert snapshot.content_hash == saved_hash and snapshot.candles == saved_candles
