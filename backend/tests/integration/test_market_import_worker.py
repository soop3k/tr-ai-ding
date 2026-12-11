from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor

from asgiref.sync import sync_to_async
from faststream.kafka import KafkaBroker
from django.conf import settings
from django.db import close_old_connections

import pytest
from rest_framework.test import APIClient

from jobs.models import Inbox, Job, JobAttempt, Outbox
from jobs.worker import JobWorker
from market_data.models import Candle, ImportRun, Instrument, ProviderMapping
from market_data.provider_port import (
    Candle as ProviderCandle,
    ProviderError,
    ProviderErrorCode,
    ProviderProvenance,
    ProviderResult,
)
from market_data.providers.alpaca import AlpacaStockHistoricalAdapter
from messaging.consumer import register_job_consumer
from messaging.outbox import OutboxPublisherAdapter
from telemetry.propagation import trace_id_from_headers


pytestmark = pytest.mark.integration
TRACE_ID = "b9ac5190ec854ec5ab166b91f434ee0f"
TRACEPARENT = f"00-{TRACE_ID}-a78409ec37daaa21-01"


def instrument() -> Instrument:
    item = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", instrument_type="STOCK", currency="USD"
    )
    ProviderMapping.objects.create(
        instrument=item,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    return item


def submit(item: Instrument, *, key=None, **changes):
    return APIClient().post(
        "/api/v1/imports",
        {"instrument_id": str(item.pk), "interval": "1D", **changes},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(key or uuid4()),
        HTTP_TRACEPARENT=TRACEPARENT,
    )


def test_equivalent_active_request_binds_new_key_and_retains_original_job():
    item = instrument()
    key = uuid4()
    initial = submit(item)
    equivalent = submit(item, key=key)
    assert initial.status_code == equivalent.status_code == 202
    assert equivalent.data["job_id"] == initial.data["job_id"]
    assert submit(item, key=key, interval="1h").status_code == 409
    Job.objects.filter(pk=initial.data["job_id"]).update(status=Job.Status.COMPLETED)
    assert submit(item, key=key).data["job_id"] == initial.data["job_id"]
    assert submit(item).data["job_id"] != initial.data["job_id"]
    assert Outbox.objects.filter(topic="system.commands").count() == 2


@pytest.mark.parametrize(
    "changes",
    [
        {"from_date": "2025-01-02T00:00:00Z"},
        {"from_date": "2025-01-03T00:00:00Z", "to_date": "2025-01-02T00:00:00Z"},
        {"from_date": "2020-01-01T00:00:00Z", "to_date": "2025-01-01T00:00:00Z"},
    ],
)
def test_invalid_ranges_do_not_enqueue(changes):
    assert submit(instrument(), **changes).status_code == 400
    assert not Job.objects.exists()
    assert not ImportRun.objects.exists()
    assert not Outbox.objects.exists()


def provider_result(request):
    opened = datetime(2025, 1, 2, tzinfo=timezone.utc)
    candle = ProviderCandle(
        open_time=opened,
        close_time=opened + timedelta(days=1),
        open=Decimal("100"),
        high=Decimal("102"),
        low=Decimal("98"),
        close=Decimal("101"),
        volume=Decimal("300"),
    )
    return ProviderResult(
        candles=(candle,),
        provenance=ProviderProvenance(
            provider="alpaca",
            provider_symbol=request.instrument.ticker,
            feed=request.feed,
            adjustment=request.adjustment,
            delayed=True,
            fetched_at=opened + timedelta(days=1),
        ),
    )


async def wait_for(check):
    async with asyncio.timeout(30):
        while not await sync_to_async(check)():
            await asyncio.sleep(0.1)


def configure_fake_provider(monkeypatch, fn):
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    # Provider configuration is validated at Django startup. Changing the
    # environment after startup does not configure the adapter registry.
    monkeypatch.setattr(settings, "MARKET_DATA_ALPACA_API_KEY", "fixture-key")
    monkeypatch.setattr(settings, "MARKET_DATA_ALPACA_API_SECRET", "fixture-secret")
    monkeypatch.setattr(settings, "MARKET_DATA_ALPACA_FEED", "iex")
    monkeypatch.setattr(
        settings, "MARKET_DATA_PROVIDER_CONFIGURED", {"ALPACA": True, "TWELVE_DATA": False}
    )
    monkeypatch.setattr(AlpacaStockHistoricalAdapter, "historical_bars", fn)


def create_queued_import():
    accepted = submit(
        instrument(), from_date="2025-01-01T00:00:00Z", to_date="2025-01-04T00:00:00Z"
    )
    assert accepted.status_code == 202
    job = Job.objects.get(pk=accepted.data["job_id"])
    return job, Outbox.objects.get(pk=job.active_message_id)


def test_real_faststream_path_recovers_publication_and_retries_provider_once(
    infrastructure, monkeypatch
):
    from crewai import LLM

    llm_calls = []

    def forbid_llm(*_args, **_kwargs):
        llm_calls.append(True)
        raise AssertionError("market import must not invoke an LLM")

    monkeypatch.setattr(LLM, "call", forbid_llm)
    monkeypatch.setattr(LLM, "__new__", staticmethod(forbid_llm))

    calls = []

    def fail_once(_adapter, request):
        calls.append(request)
        if len(calls) == 1:
            raise ProviderError(ProviderErrorCode.RATE_LIMITED, "fixture-secret")
        return provider_result(request)

    configure_fake_provider(monkeypatch, fail_once)
    job, original = create_queued_import()
    assert job.status == Job.Status.PENDING
    assert not calls and not JobAttempt.objects.exists() and not Candle.objects.exists()
    assert ImportRun.objects.get(job=job).requested_from == datetime(
        2025, 1, 1, tzinfo=timezone.utc
    )

    async def execute():
        broker = KafkaBroker(infrastructure["kafka"])
        register_job_consumer(broker, JobWorker(worker_id="market-integration"))
        publisher = OutboxPublisherAdapter(broker)
        # Disconnection keeps the durable command pending rather than losing it.
        with pytest.raises(Exception):
            await publisher.publish_once()
        await original.arefresh_from_db()
        assert original.published_at is None
        assert original.last_error == "OUTBOX_PUBLISH_FAILED"

        async with broker:
            await broker.start()
            assert await publisher.publish_once() >= 1
            await wait_for(lambda: Job.objects.get(pk=job.pk).status == Job.Status.RETRYING)
            retrying = await Job.objects.aget(pk=job.pk)
            retry_command = await Outbox.objects.aget(pk=retrying.active_message_id)
            assert retry_command.lease_until is not None
            assert retry_command.lease_until > datetime.now(timezone.utc)
            assert await publisher.publish_once() == 0
            await wait_for(
                lambda: Outbox.objects.filter(
                    pk=retry_command.pk, lease_until__lte=datetime.now(timezone.utc)
                ).exists()
            )
            assert await publisher.publish_once() >= 1
            await wait_for(lambda: Job.objects.get(pk=job.pk).status == Job.Status.COMPLETED)
            # Publish the already-resolved command again through real Kafka.
            await broker.publish(
                original.payload,
                original.topic,
                key=original.message_key.encode(),
                headers=original.headers,
            )
            from aiokafka import AIOKafkaConsumer

            verifier = AIOKafkaConsumer(
                bootstrap_servers=infrastructure["kafka"],
                group_id="traiding.system.diagnostics.v1",
            )
            await verifier.start()
            try:
                from aiokafka.structs import TopicPartition

                async with asyncio.timeout(10):
                    partition = TopicPartition(original.topic, 0)
                    end_offsets = await verifier.end_offsets([partition])
                    assert end_offsets[partition] >= 3
                    while (await verifier.committed(partition) or 0) < end_offsets[partition]:
                        await asyncio.sleep(0.1)
            finally:
                await verifier.stop()

    asyncio.run(execute())
    job.refresh_from_db()
    run = ImportRun.objects.get(job=job)
    attempts = list(JobAttempt.objects.filter(job=job).order_by("attempt_number"))
    assert [attempt.status for attempt in attempts] == ["FAILED", "COMPLETED"]
    assert attempts[0].error_code == "RATE_LIMITED"
    assert (
        attempts[0].trace_id
        == attempts[1].trace_id
        == trace_id_from_headers(original.headers)
        == TRACE_ID
    )
    assert attempts[0].steps.get().step_id == "market_import"
    assert (
        Inbox.objects.filter(message_id__in=[attempt.message_id for attempt in attempts]).count()
        == 2
    )
    assert run.status == ImportRun.Status.COMPLETED
    assert run.inserted_count == 1 and run.provider_symbol == "AAPL"
    assert Candle.objects.count() == 1
    assert job.result["candles"] == 1
    assert len(calls) == 2 and not llm_calls
    assert (calls[0].start, calls[0].end) == (calls[1].start, calls[1].end)
    assert "fixture-secret" not in repr([job.result, attempts[0].error_message, run.issues])


def test_expired_attempt_cannot_persist_and_manual_retry_stays_market_import(monkeypatch):
    from jobs.maintenance import reap_expired_leases
    from market_data.import_flow import FetchedMarketImport
    from market_data.import_job import load_import_request

    configure_fake_provider(monkeypatch, lambda _adapter, request: provider_result(request))
    job, original = create_queued_import()
    first = JobWorker(worker_id="old-owner")
    claimed = first.claim(original.message_id)
    assert claimed and first.heartbeat(claimed)
    request = load_import_request(job.pk)
    Job.objects.filter(pk=job.pk).update(
        lease_until=datetime.now(timezone.utc) - timedelta(seconds=1)
    )
    assert reap_expired_leases() == 1
    assert Inbox.objects.get(message_id=original.message_id).outcome == Inbox.Outcome.IGNORED

    retried = APIClient().post(
        f"/api/v1/system/jobs/{job.pk}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert retried.status_code == 202
    job.refresh_from_db()
    next_command = Outbox.objects.get(pk=job.active_message_id)
    assert next_command.payload["message_type"] == "ImportMarketData"
    assert next_command.payload["causation_id"] == str(original.message_id)
    assert job.generation == 2

    successor = JobWorker(worker_id="new-owner")
    assert asyncio.run(successor.process_message(next_command.payload, next_command.headers))
    run = ImportRun.objects.get(job=job)
    assert run.status == ImportRun.Status.COMPLETED
    assert not first.finalize_success(
        claimed, {}, fetched=FetchedMarketImport(provider_result(request), {"stale": True})
    )
    run.refresh_from_db()
    assert not run.selected_route["stale"]
    assert run.inserted_count == 1 and run.updated_count == 0
    assert Candle.objects.count() == 1


@pytest.mark.parametrize(
    ("code", "attempts"),
    [(ProviderErrorCode.PROVIDER_UNAVAILABLE, 3), (ProviderErrorCode.DATA_INCOMPATIBLE, 1)],
)
def test_attempt_budget_and_permanent_provider_failure(monkeypatch, code, attempts):
    def fail(_adapter, _request):
        raise ProviderError(code, "external details must not escape")

    configure_fake_provider(monkeypatch, fail)
    job, command = create_queued_import()
    worker = JobWorker(worker_id="market-test")
    for number in range(1, attempts + 1):
        assert asyncio.run(worker.process_message(command.payload, command.headers))
        job.refresh_from_db()
        assert job.attempt_count == number
        if number < attempts:
            assert job.status == Job.Status.RETRYING
            assert ImportRun.objects.get(job=job).status == ImportRun.Status.PENDING
            command = Outbox.objects.get(pk=job.active_message_id)

    assert job.status == Job.Status.FAILED and job.error_code == code
    assert Inbox.objects.count() == attempts
    run = ImportRun.objects.get(job=job)
    assert run.status == ImportRun.Status.FAILED and run.issues == [code]
    assert not Candle.objects.exists()
    assert Outbox.objects.filter(topic="system.commands").count() == attempts
    assert job.error_message == "Market import Flow failed"


def test_flow_timeout_records_retry_without_late_candle_effect(monkeypatch):
    from threading import Event

    from jobs.application import JOB_REGISTRY, JobTypePolicy

    released = Event()

    def slow_provider(_adapter, request):
        assert released.wait(5)
        return provider_result(request)

    configure_fake_provider(monkeypatch, slow_provider)
    monkeypatch.setitem(
        JOB_REGISTRY,
        "MARKET_IMPORT",
        JobTypePolicy("MARKET_IMPORT", timeout_seconds=1, heartbeat_seconds=1),
    )
    job, command = create_queued_import()
    worker = JobWorker(worker_id="slow-provider")

    async def execute():
        try:
            assert await worker.process_message(command.payload, command.headers)
        finally:
            released.set()

    asyncio.run(execute())
    job.refresh_from_db()
    assert job.status == Job.Status.RETRYING
    assert job.error_code == "FLOW_STEP_TIMEOUT"
    assert not Candle.objects.exists()
    assert ImportRun.objects.get(job=job).status == ImportRun.Status.PENDING


def test_sdk_http_request_has_timeout_and_no_hidden_rate_limit_retries(monkeypatch):
    from requests import Response, Session
    from market_data.provider_port import Adjustment, DataRequest, Feed, Interval
    from market_data.provider_port import Instrument as ProviderInstrument
    from market_data.provider_port import InstrumentType

    seen = []

    def respond(_session, _method, _url, **options):
        seen.append(options)
        response = Response()
        response.status_code = 429
        response._content = b'{"error":"fixture"}'
        return response

    monkeypatch.setattr(Session, "request", respond)
    adapter = AlpacaStockHistoricalAdapter(api_key="fixture-key", api_secret="fixture-secret")
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    request = DataRequest(
        instrument=ProviderInstrument("AAPL", "XNAS", InstrumentType.STOCK),
        interval=Interval.DAY,
        start=start,
        end=start + timedelta(days=1),
        feed=Feed.IEX,
        adjustment=Adjustment.RAW,
    )
    with pytest.raises(ProviderError) as raised:
        adapter.historical_bars(request)
    assert raised.value.code == ProviderErrorCode.RATE_LIMITED
    assert len(seen) == 1
    assert 0 < seen[0]["timeout"] <= 10


def test_concurrent_equivalent_requests_create_one_job_and_command():
    item = instrument()
    key = uuid4()

    def post(index):
        try:
            return submit(item, key=key if index % 2 else None)
        finally:
            close_old_connections()

    with ThreadPoolExecutor(max_workers=4) as pool:
        responses = list(pool.map(post, range(8)))
    assert all(response.status_code == 202 for response in responses)
    assert len({response.data["job_id"] for response in responses}) == 1
    assert Job.objects.count() == ImportRun.objects.count() == Outbox.objects.count() == 1


def test_import_post_uses_existing_csrf_boundary():
    item = instrument()
    client = APIClient(enforce_csrf_checks=True)
    data = {"instrument_id": str(item.pk), "interval": "1D"}
    assert (
        client.post(
            "/api/v1/imports", data, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
        ).status_code
        == 403
    )
    assert not Job.objects.exists()
    csrf = client.get("/api/v1/system/csrf").data["csrf_token"]
    assert (
        client.post(
            "/api/v1/imports",
            data,
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
            HTTP_X_CSRFTOKEN=csrf,
        ).status_code
        == 202
    )
