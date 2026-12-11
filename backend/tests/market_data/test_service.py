from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from jobs.models import Job
from market_data.models import Candle, ImportRun, Instrument
from market_data.provider_port import (
    Adjustment,
    Candle as ProviderCandle,
    DataRequest,
    Feed,
    Instrument as ProviderInstrument,
    InstrumentType,
    Interval,
    ProviderCapability,
    ProviderProvenance,
    ProviderResult,
)
from market_data.service import (
    IncompatibleRoute,
    MarketDataService,
    RouteSelectionError,
)

pytestmark = pytest.mark.django_db


class FakeProvider:
    def __init__(self, name, capabilities):
        self.name = name
        self._capabilities = tuple(capabilities)

    def capabilities(self):
        return self._capabilities

    def historical_bars(self, request):  # pragma: no cover - route tests do not fetch
        raise AssertionError(request)


def request(**overrides):
    values = dict(
        instrument=ProviderInstrument("AAPL", "XNAS", InstrumentType.STOCK),
        interval=Interval.DAY,
        start=datetime(2024, 1, 1, tzinfo=timezone.utc),
        end=datetime(2024, 1, 5, tzinfo=timezone.utc),
        feed=Feed.IEX,
        adjustment=Adjustment.RAW,
    )
    values.update(overrides)
    return DataRequest(**values)


def capability(provider="ALPACA", **overrides):
    values = dict(
        provider=provider,
        instruments=(InstrumentType.STOCK,),
        intervals=(Interval.DAY,),
        feeds=(Feed.IEX,),
        adjustments=(Adjustment.RAW,),
    )
    values.update(overrides)
    return ProviderCapability(**values)


def candle(day, close="101"):
    start = datetime(2024, 1, day, tzinfo=timezone.utc)
    return ProviderCandle(
        open_time=start,
        close_time=start + timedelta(days=1),
        open=Decimal("100"),
        high=Decimal("102"),
        low=Decimal("99"),
        close=Decimal(close),
        volume=Decimal("10"),
    )


def result(*candles, symbol="AAPL", fetched_at=None):
    return ProviderResult(
        candles=tuple(candles),
        provenance=ProviderProvenance(
            provider="alpaca",
            provider_symbol=symbol,
            feed=Feed.IEX,
            adjustment=Adjustment.RAW,
            delayed=True,
            adapter_version="alpaca-test-1",
            fetched_at=fetched_at or datetime(2024, 1, 10, tzinfo=timezone.utc),
        ),
    )


def instrument():
    return Instrument.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
        name="Apple Inc.",
    )


def run_for(instrument):
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="hash",
    )
    return ImportRun.objects.create(
        job=job,
        instrument=instrument,
        interval="1D",
        provider="ALPACA",
        requested_from=datetime(2024, 1, 1, tzinfo=timezone.utc),
        requested_to=datetime(2024, 1, 5, tzinfo=timezone.utc),
    )


def test_select_route_uses_compatible_capability_and_rejects_incompatible_routes():
    service = MarketDataService(
        [
            FakeProvider("ALPACA", [capability(feeds=(Feed.SIP,))]),
            FakeProvider("ALPACA", [capability(adjustments=(Adjustment.ADJUSTED,))]),
        ]
    )

    with pytest.raises(IncompatibleRoute):
        service.select_route(request())

    with pytest.raises(RouteSelectionError):
        service.select_route(request(feed=Feed.SIP, adjustment=Adjustment.ADJUSTED))


def test_duplicate_pages_upsert_once_and_preserve_provenance():
    target = instrument()
    run = run_for(target)
    service = MarketDataService([])

    first = service.upsert_candles(target, "1D", result(candle(1), candle(2)))
    second = service.upsert_candles(target, "1D", result(candle(2, "999"), candle(3)))

    assert (first.inserted, first.updated) == (2, 0)
    assert (second.inserted, second.updated) == (1, 1)
    assert Candle.objects.count() == 3
    updated = Candle.objects.get(instrument=target, open_time=candle(2).open_time)
    assert updated.close == Decimal("999")
    assert updated.provider_symbol == "AAPL"
    assert updated.feed == "iex"
    assert updated.adjustment == "raw"
    assert updated.delayed is True
    assert updated.adapter_version == "alpaca-test-1"

    finalized = service.finalize_import_run(
        run, inserted=3, updated=1, actual_from=candle(1).open_time, actual_to=candle(3).close_time
    )
    repeated = service.finalize_import_run(run, inserted=99, updated=99)
    assert finalized.status == ImportRun.Status.COMPLETED
    assert repeated.pk == finalized.pk
    run.refresh_from_db()
    assert run.inserted_count == 3
    assert run.updated_count == 1
    assert run.actual_from == candle(1).open_time


def test_import_overlap_preserves_already_verified_closed_candle():
    target = instrument()
    service = MarketDataService([])
    service.upsert_candles(target, "1D", result(candle(1)))

    summary = service.upsert_candles(target, "1D", result(candle(1, "999")), preserve_closed=True)

    stored = Candle.objects.get(instrument=target, open_time=candle(1).open_time)
    assert (summary.inserted, summary.updated) == (0, 0)
    assert stored.close == Decimal("101")


def test_retry_partial_range_can_finalize_with_missing_count_and_quality():
    target = instrument()
    run = run_for(target)
    service = MarketDataService([])
    service.upsert_candles(target, "1D", result(candle(1)))

    service.finalize_import_run(
        run,
        inserted=1,
        updated=0,
        missing=3,
        issues=["provider returned partial range"],
        status=ImportRun.Status.FAILED,
    )
    run.refresh_from_db()
    assert run.status == ImportRun.Status.FAILED
    assert run.missing_count == 3
    assert run.issues == ["provider returned partial range"]
    assert Candle.objects.count() == 1
