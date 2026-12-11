from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from django.db import IntegrityError
from django.db.migrations.executor import MigrationExecutor
from django.db import transaction
from django.db import connection

from jobs.models import Job
from market_data.models import (
    Candle,
    ImportRun,
    Instrument,
    InstrumentMutation,
    JobIdempotencyKey,
    ProviderCapability,
    ProviderMapping,
    SourceStatus,
)


pytestmark = [pytest.mark.django_db, pytest.mark.unit]


def _instrument(**overrides):
    values = {
        "ticker": "AAPL",
        "exchange": "XNAS",
        "currency": "USD",
        "instrument_type": Instrument.InstrumentType.STOCK,
        "name": "Apple Inc.",
    }
    values.update(overrides)
    return Instrument.objects.create(**values)


def test_canonical_identity_and_provider_mapping_are_unique():
    instrument = _instrument()
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )

    with transaction.atomic(), pytest.raises(IntegrityError):
        Instrument.objects.create(
            ticker="AAPL",
            exchange="XNAS",
            currency="USD",
            instrument_type=Instrument.InstrumentType.STOCK,
            name="Duplicate",
        )

    with transaction.atomic(), pytest.raises(IntegrityError):
        ProviderMapping.objects.create(
            instrument=instrument,
            provider="ALPACA",
            provider_symbol="AAPL",
            venue="XNAS",
        )


def test_capability_and_source_status_are_scoped_by_route():
    SourceStatus.objects.create(provider="ALPACA", market="US", feed="iex")
    ProviderCapability.objects.create(
        provider="ALPACA",
        market="US",
        data_type="OHLCV",
        interval="1D",
        feed="iex",
        adjustment="raw",
        supported=True,
    )

    with transaction.atomic(), pytest.raises(IntegrityError):
        SourceStatus.objects.create(provider="ALPACA", market="US", feed="iex")

    with transaction.atomic(), pytest.raises(IntegrityError):
        ProviderCapability.objects.create(
            provider="ALPACA",
            market="US",
            data_type="OHLCV",
            interval="1D",
            feed="iex",
            adjustment="raw",
            supported=True,
        )


def test_candle_identity_includes_feed_and_adjustment_and_retains_provenance():
    instrument = _instrument()
    open_time = datetime(2026, 1, 2, 14, 30, tzinfo=timezone.utc)
    common = {
        "instrument": instrument,
        "interval": "1D",
        "open_time": open_time,
        "close_time": datetime(2026, 1, 2, 21, 0, tzinfo=timezone.utc),
        "open": Decimal("100.00"),
        "high": Decimal("110.00"),
        "low": Decimal("99.00"),
        "close": Decimal("108.00"),
        "currency": "USD",
        "provider": "ALPACA",
        "provider_symbol": "AAPL",
        "fetched_at": datetime(2026, 1, 3, tzinfo=timezone.utc),
    }
    Candle.objects.create(**common, feed="iex", adjustment="raw")
    Candle.objects.create(**common, feed="sip", adjustment="raw")
    Candle.objects.create(**common, feed="iex", adjustment="split_adjusted")

    with transaction.atomic(), pytest.raises(IntegrityError):
        Candle.objects.create(**common, feed="iex", adjustment="raw")


def test_import_run_links_existing_mvp0_job_and_keeps_route_checkpoint():
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="a" * 64,
    )
    instrument = _instrument()
    run = ImportRun.objects.create(
        job=job,
        instrument=instrument,
        interval="1D",
        provider="ALPACA",
        provider_symbol="AAPL",
        feed="iex",
        adjustment="raw",
        selected_route={"provider": "ALPACA", "feed": "iex"},
        checkpoint={"next_page_token": "page-2"},
    )

    assert run.job_id == job.id
    assert run.selected_route["feed"] == "iex"
    assert run.checkpoint["next_page_token"] == "page-2"


def test_existing_idempotency_tables_are_represented_by_models():
    instrument = _instrument()
    mutation = InstrumentMutation.objects.create(
        key=uuid4(),
        instrument=instrument,
        request_hash="a" * 64,
        response={"id": str(instrument.pk)},
    )
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="b" * 64,
    )
    idempotency_key = JobIdempotencyKey.objects.create(key=uuid4(), job=job, request_hash="c" * 64)

    assert InstrumentMutation.objects.get(pk=mutation.pk).response == {"id": str(instrument.pk)}
    assert InstrumentMutation.objects.get(pk=mutation.pk).instrument_id == instrument.pk
    assert JobIdempotencyKey.objects.get(pk=idempotency_key.pk).job_id == job.pk


@pytest.mark.django_db(transaction=True)
def test_market_data_migration_can_roll_back_without_touching_jobs():
    executor = MigrationExecutor(connection)
    applied = executor.loader.applied_migrations
    original_leaves = [
        key
        for key, node in executor.loader.graph.node_map.items()
        if key in applied and all(child.key not in applied for child in node.children)
    ]

    try:
        executor.migrate([("market_data", None)])
        tables = connection.introspection.table_names()
        assert "market_data_instrument" not in tables
        assert "jobs_job" in tables

        executor = MigrationExecutor(connection)
        executor.migrate([("market_data", "0001_initial")])
        assert "market_data_instrument" in connection.introspection.table_names()
    finally:
        # Rolling back market_data also removes dependent apps' migrations.
        # Restore the entry schema before the next test reuses this database.
        MigrationExecutor(connection).migrate(original_leaves)
