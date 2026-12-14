from __future__ import annotations

import hashlib
import json
from uuid import uuid4

import pytest
from django.db import IntegrityError

from jobs.application import accept_market_import, accept_source_test
from jobs.models import Job
from market_data.models import ImportRun, Instrument, ProviderMapping

pytestmark = [pytest.mark.django_db, pytest.mark.unit]


def _instrument() -> Instrument:
    instrument = Instrument.objects.create(
        ticker="AAPL",
        exchange="NASDAQ",
        currency="USD",
        instrument_type="STOCK",
        name="Apple",
    )
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="NASDAQ",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    return instrument


def _import(instrument: Instrument, key=None):
    return accept_market_import(
        payload={
            "instrument_id": str(instrument.id),
            "interval": "1D",
            "history_days": 30,
            "feed": "iex",
            "adjustment": "raw",
        },
        idempotency_key=key or uuid4(),
    )


def _source_test(key=None):
    return accept_source_test(
        provider="ALPACA", feed="iex", configured=True, idempotency_key=key or uuid4()
    )


def _existing_job(*, key, job_type, payload):
    digest = hashlib.sha256(
        json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    ).hexdigest()
    return Job.objects.create(
        job_type=job_type,
        payload=payload,
        active_message_id=uuid4(),
        request_idempotency_key=key,
        request_hash=digest,
        config_snapshot={},
    )


def test_market_import_uses_approved_alpaca_mapping_and_records_route():
    instrument = _instrument()

    accepted = _import(instrument)

    run = ImportRun.objects.get(job=accepted.job)
    assert accepted.job.payload["provider_symbol"] == "AAPL"
    assert run.provider == "ALPACA"
    assert run.provider_symbol == "AAPL"
    assert run.feed == "iex"


def test_identical_active_market_import_with_new_key_replays_job():
    instrument = _instrument()
    first = _import(instrument)

    replay = _import(instrument)

    assert replay.replay is True
    assert replay.job.id == first.job.id
    assert ImportRun.objects.count() == 1


@pytest.mark.parametrize("job_type", ["SOURCE_TEST", "MARKET_IMPORT"])
def test_job_acceptance_reloads_existing_job_when_insert_loses_race(monkeypatch, job_type):
    key = uuid4()
    instrument = None
    if job_type == "SOURCE_TEST":
        payload = {"provider": "ALPACA", "feed": "iex"}

        def accept():
            return _source_test(key)

    else:
        instrument = _instrument()
        payload = {
            "instrument_id": str(instrument.id),
            "interval": "1D",
            "history_days": 30,
            "feed": "iex",
            "adjustment": "raw",
        }
        existing_key = key

        def accept():
            return _import(instrument, existing_key)

    if job_type == "SOURCE_TEST":
        existing_key = key
    existing = _existing_job(key=existing_key, job_type=job_type, payload=payload)
    monkeypatch.setattr(Job.objects, "select_for_update", lambda: Job.objects.none())
    monkeypatch.setattr(
        Job.objects,
        "create",
        lambda **kwargs: (_ for _ in ()).throw(IntegrityError("duplicate key")),
    )

    # Existing-key lookup occurs before insertion; verify the conflict is
    # correctly recognized and the durable job is returned.
    accepted = accept()

    assert accepted.replay is True
    assert accepted.job.id == existing.id
    assert Job.objects.count() == 1


def test_active_source_test_with_a_new_key_replays_existing_business_job():
    first = _source_test()

    replay = _source_test()

    assert replay.replay is True
    assert replay.job.id == first.job.id
    assert Job.objects.filter(job_type="SOURCE_TEST").count() == 1


def test_terminal_source_test_does_not_block_a_new_business_job():
    first = _source_test()
    Job.objects.filter(pk=first.job.pk).update(status=Job.Status.COMPLETED)

    second = _source_test()

    assert second.replay is False
    assert second.job.id != first.job.id


def test_twelve_feed_submission_snapshots_the_twelve_mapping_and_route(settings):
    from rest_framework.test import APIClient
    from market_data.import_job import load_import_request

    instrument = _instrument()
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="TWELVE_DATA",
        provider_symbol="AAPL",
        venue=instrument.exchange,
        verification_status="VERIFIED",
    )
    response = APIClient().post(
        "/api/v1/imports",
        {"instrument_id": str(instrument.pk), "interval": "1D", "feed": "twelve_data"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    run = ImportRun.objects.get(job_id=response.data["job_id"])
    assert run.provider == "TWELVE_DATA"
    assert run.provider_symbol == "AAPL"
    assert load_import_request(run.job_id).feed.value == "twelve_data"


def test_import_preserves_the_explicit_verified_venue():
    from rest_framework.test import APIClient

    from market_data.import_job import load_import_request

    instrument = Instrument.objects.create(
        ticker="MSFT",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
        timezone="America/New_York",
        name="Microsoft",
    )
    for venue in ("XNAS", "XNGS"):
        ProviderMapping.objects.create(
            instrument=instrument,
            provider="TWELVE_DATA",
            provider_symbol="MSFT",
            venue=venue,
            verification_status="VERIFIED",
        )
    client = APIClient()
    body = {"instrument_id": str(instrument.pk), "interval": "1D", "feed": "twelve_data"}
    rejected = client.post(
        "/api/v1/imports",
        {**body, "provider_venue": "XNYS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert rejected.status_code == 422
    assert not ImportRun.objects.exists()
    response = client.post(
        "/api/v1/imports",
        {**body, "provider_venue": "XNGS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    run = ImportRun.objects.get(job_id=response.data["job_id"])
    assert load_import_request(run.job_id).venue == "XNGS"


def test_twelve_default_import_uses_only_recent_verified_window_without_inventing_sessions(
    settings,
):
    from datetime import timedelta
    from django.utils import timezone
    from rest_framework.test import APIClient

    from market_data.import_job import load_import_request
    from market_data.models import SourceStatus
    from market_data.twelve_capability import load_twelve_capability

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": False, "TWELVE_DATA": True}
    source_time = timezone.now()
    start = source_time - timedelta(days=5)
    end = source_time - timedelta(days=1)
    instrument = Instrument.objects.create(
        ticker="AAPL",
        exchange="XNGS",
        currency="USD",
        instrument_type="STOCK",
        name="Apple",
        timezone="America/New_York",
    )
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="TWELVE_DATA",
        provider_symbol="AAPL",
        venue="XNGS",
        verification_status="VERIFIED",
    )
    SourceStatus.objects.create(
        provider="TWELVE_DATA",
        feed="twelve_data",
        status="UP",
        checked_at=source_time,
        capabilities={
            "provider_symbol": "AAPL",
            "provider_venue": "XNGS",
            "currency": "USD",
            "timezone": "America/New_York",
            "instrument_type": "STOCK",
            "coverage_start": start.isoformat(),
            "coverage_end": end.isoformat(),
            "observed_daily_opens": [start.isoformat(), (start + timedelta(days=3)).isoformat()],
        },
    )
    response = APIClient().post(
        "/api/v1/imports",
        {"instrument_id": str(instrument.pk), "interval": "1D", "feed": "twelve_data"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    request = load_import_request(ImportRun.objects.get(job_id=response.data["job_id"]).job_id)
    assert (request.start, request.end) == (start, end)
    (capability,) = load_twelve_capability(request.instrument)
    assert capability.session_opens == ()  # observed provider bars do not define the calendar


@pytest.mark.django_db(transaction=True)
def test_rate_limited_import_persists_retry_delay_in_existing_outbox(monkeypatch):
    import asyncio
    from datetime import timedelta

    from django.utils import timezone
    from jobs import worker
    from jobs.models import Outbox
    from market_data.import_flow import MarketImportFailure
    from messaging.outbox import DjangoOutboxStore

    instrument = _instrument()
    accepted = _import(instrument)
    first = Outbox.objects.get(message_id=accepted.job.active_message_id)
    first.published_at = timezone.now()
    first.save(update_fields=["published_at"])

    async def blocked(claimed):
        return MarketImportFailure("RATE_LIMITED", retry_after_seconds=45)

    service = worker.JobWorker(worker_id="retry-regression")
    monkeypatch.setattr(service, "_run_market_import", blocked)
    before = timezone.now()
    assert asyncio.run(service.process_message(first.payload, first.headers))
    accepted.job.refresh_from_db()
    delayed = Outbox.objects.get(message_id=accepted.job.active_message_id)
    assert delayed.lease_until >= before + timedelta(seconds=45)
    assert delayed.claimed_at is None
    assert not asyncio.run(DjangoOutboxStore().pending(10))
