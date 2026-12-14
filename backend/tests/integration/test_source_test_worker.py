import asyncio
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from faststream.kafka import KafkaBroker
from rest_framework.test import APIClient

from jobs.models import Inbox, Job
from jobs.worker import JobWorker
from market_data.models import Candle, SourceStatus
from market_data.provider_port import (
    Candle as ProviderCandle,
    Feed,
    ProviderError,
    ProviderErrorCode,
    ProviderProvenance,
    ProviderResult,
)
from market_data.source_test_flow import _probe
from market_data.providers.alpaca import AlpacaStockHistoricalAdapter
from messaging.consumer import register_job_consumer
from messaging.outbox import OutboxPublisherAdapter

pytestmark = pytest.mark.integration
SECRET = "fixture-secret-never-returned"


@pytest.mark.django_db
def test_sip_source_probe_does_not_verify_entitlement_from_candle_success(settings, monkeypatch):
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": False}
    settings.MARKET_DATA_ALPACA_FEED = "sip"
    settings.MARKET_DATA_SOURCE_PROBES = {"ALPACA": "NVDA:XNAS:STOCK"}
    settings.MARKET_DATA_ALPACA_API_KEY = "fixture-key"
    settings.MARKET_DATA_ALPACA_API_SECRET = SECRET

    monkeypatch.setattr(
        AlpacaStockHistoricalAdapter,
        "_sip_entitlement_is_verified",
        staticmethod(lambda: False),
    )

    def deny_latest_quote(self, *, symbol):
        raise ProviderError(ProviderErrorCode.AUTHENTICATION_FAILED, SECRET)

    monkeypatch.setattr(AlpacaStockHistoricalAdapter, "quote", deny_latest_quote)
    observation = _probe(Feed.SIP)

    assert observation.error_code == ProviderErrorCode.AUTHENTICATION_FAILED.value
    assert observation.capability() == {}


@pytest.mark.parametrize("provider_error", [None, ProviderErrorCode.RATE_LIMITED])
def test_source_test_executes_real_flow_through_kafka_and_persists_safe_status(
    infrastructure, settings, monkeypatch, provider_error
):
    from crewai import LLM

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": False}
    settings.MARKET_DATA_ALPACA_FEED = "iex"
    settings.MARKET_DATA_SOURCE_PROBES = {"ALPACA": "NVDA:XNAS:STOCK"}
    settings.MARKET_DATA_ALPACA_API_KEY = "fixture-key"
    settings.MARKET_DATA_ALPACA_API_SECRET = SECRET
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    calls = []

    def forbid_llm(*_args, **_kwargs):
        pytest.fail("Source probe must not call an LLM")

    def historical_bars(_adapter, request):
        calls.append(request)
        if provider_error:
            raise ProviderError(provider_error, SECRET)
        return ProviderResult(
            candles=(
                ProviderCandle(
                    open_time=request.start,
                    close_time=request.start + timedelta(days=1),
                    open=Decimal("100"),
                    high=Decimal("110"),
                    low=Decimal("90"),
                    close=Decimal("105"),
                ),
            ),
            provenance=ProviderProvenance("alpaca", "NVDA", request.feed, request.adjustment),
        )

    monkeypatch.setattr(LLM, "call", forbid_llm)
    monkeypatch.setattr(AlpacaStockHistoricalAdapter, "historical_bars", historical_bars)
    client = APIClient()
    before = client.get("/api/v1/sources")
    assert before.data["sources"][0]["status"] == "UNKNOWN"
    response = client.post(
        "/api/v1/sources/ALPACA/test", {}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
    )
    assert response.status_code == 202
    assert not calls and not SourceStatus.objects.exists()
    job = Job.objects.get(pk=response.data["job_id"])
    expected = Job.Status.FAILED if provider_error else Job.Status.COMPLETED

    async def execute():
        broker = KafkaBroker(infrastructure["kafka"])
        register_job_consumer(broker, JobWorker(worker_id="source-test-integration"))
        async with broker:
            await broker.start()
            assert await OutboxPublisherAdapter(broker).publish_once() == 1
            async with asyncio.timeout(30):
                while True:
                    await job.arefresh_from_db()
                    if job.status in {Job.Status.COMPLETED, Job.Status.FAILED}:
                        break
                    await asyncio.sleep(0.1)

    asyncio.run(execute())
    assert job.status == expected
    assert job.error_code == provider_error
    assert len(calls) == 1
    assert calls[0].feed == "iex"
    assert calls[0].instrument.ticker == "NVDA"
    assert calls[0].limit == 1
    assert Inbox.objects.filter(message_id=job.active_message_id).count() == 1
    assert not Candle.objects.exists()
    after = client.get("/api/v1/sources")
    snapshot = after.data["sources"][0]
    assert snapshot["status"] == ("DEGRADED" if provider_error else "UP")
    assert snapshot["feed"] == "iex"
    assert snapshot["checked_at"]
    assert snapshot["error_code"] == provider_error
    assert SECRET not in after.content.decode()
    assert SECRET not in client.get(response.data["status_url"]).content.decode()
