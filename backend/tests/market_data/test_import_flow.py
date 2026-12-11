from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from market_data import import_flow
from market_data.import_flow import _fetch_with_providers
from market_data.provider_port import (
    Adjustment,
    Candle,
    DataRequest,
    Feed,
    Instrument,
    InstrumentType,
    Interval,
    ProviderCapability,
    ProviderError,
    ProviderErrorCode,
    ProviderProvenance,
    ProviderResult,
)


def req():
    return DataRequest(
        Instrument("AAPL", "XNAS", InstrumentType.STOCK),
        Interval.DAY,
        datetime(2026, 6, 1, tzinfo=timezone.utc),
        datetime(2026, 6, 4, tzinfo=timezone.utc),
        Feed.TWELVE_DATA,
        Adjustment.RAW,
    )


class Provider:
    def __init__(self, name, feed, outcome, opens=(), instrument=None):
        self.name, self.feed, self.outcome, self.opens, self.instrument = (
            name,
            feed,
            outcome,
            opens,
            instrument,
        )

    def capabilities(self):
        return (
            ProviderCapability(
                provider=self.name,
                instruments=(InstrumentType.STOCK,),
                intervals=(Interval.DAY,),
                feeds=(self.feed,),
                adjustments=(Adjustment.RAW,),
                provider_symbol="AAPL",
                instrument=self.instrument,
                session_opens=self.opens,
                methodology="test-series-v1",
            ),
        )

    def historical_bars(self, request):
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def result(provider, feed):
    return ProviderResult(
        (),
        ProviderProvenance(
            provider=provider, provider_symbol="AAPL", feed=feed, adjustment=Adjustment.RAW
        ),
    )


@pytest.mark.unit
def test_import_falls_back_only_to_another_compatible_provider_after_unavailability():
    unavailable = ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, "private failure", "first")
    primary = Provider("FIRST", Feed.TWELVE_DATA, unavailable, instrument=req().instrument)
    from dataclasses import replace

    opening = req().start
    compatible_result = replace(
        result("SECOND", Feed.TWELVE_DATA),
        candles=(
            Candle(
                opening,
                opening + timedelta(days=1),
                Decimal("1"),
                Decimal("1"),
                Decimal("1"),
                Decimal("1"),
            ),
        ),
    )
    fallback = Provider("SECOND", Feed.TWELVE_DATA, compatible_result, instrument=req().instrument)

    fetched = _fetch_with_providers(req(), (primary, fallback))

    assert fetched.result.provenance.provider == "SECOND"
    assert fetched.route["provider"] == "SECOND"
    assert fetched.route["provider_symbol"] == "AAPL"
    assert fetched.route["fallback_decisions"] == [
        {"provider": "FIRST", "error_code": "PROVIDER_UNAVAILABLE"}
    ]


@pytest.mark.unit
def test_import_never_falls_back_to_incompatible_feed_or_authentication_error():
    primary = Provider(
        "FIRST",
        Feed.TWELVE_DATA,
        ProviderError(ProviderErrorCode.AUTHENTICATION_FAILED, "private failure", "first"),
    )
    incompatible = Provider("ALPACA", Feed.IEX, result("ALPACA", Feed.IEX))

    outcome = _fetch_with_providers(req(), (primary, incompatible))

    assert outcome.code == ProviderErrorCode.AUTHENTICATION_FAILED.value


@pytest.mark.unit
def test_transient_primary_failure_retains_typed_error_and_records_incompatible_peer():
    primary = Provider(
        "ALPACA",
        Feed.TWELVE_DATA,
        ProviderError(ProviderErrorCode.PROVIDER_UNAVAILABLE, "temporarily unavailable"),
    )
    incompatible = Provider("ALPACA_IEX", Feed.IEX, result("ALPACA_IEX", Feed.IEX))

    outcome = _fetch_with_providers(req(), (primary, incompatible))

    assert outcome.code == ProviderErrorCode.PROVIDER_UNAVAILABLE.value
    assert outcome.fallback_decisions[-1] == {
        "provider": "ALPACA_IEX",
        "error_code": "DATA_INCOMPATIBLE",
    }


@pytest.mark.unit
@pytest.mark.django_db
def test_import_counts_missing_bars_only_against_verified_session_opens():
    openings = tuple(datetime(2026, 6, day, 4, tzinfo=timezone.utc) for day in (1, 2, 3))
    provider = Provider(
        "TWELVE_DATA",
        Feed.TWELVE_DATA,
        result("TWELVE_DATA", Feed.TWELVE_DATA),
        opens=openings,
        instrument=req().instrument,
    )

    fetched = _fetch_with_providers(req(), (provider,))

    assert fetched.missing_count == 3
    assert fetched.session_coverage == "verified"


@pytest.mark.unit
def test_missing_session_calendar_is_reported_as_unknown_not_zero_missing():
    from dataclasses import replace

    opening = req().start
    available = replace(
        result("ALPACA", Feed.TWELVE_DATA),
        candles=(
            Candle(
                opening,
                opening + timedelta(days=1),
                Decimal("1"),
                Decimal("1"),
                Decimal("1"),
                Decimal("1"),
            ),
        ),
    )
    provider = Provider("ALPACA", Feed.TWELVE_DATA, available)

    fetched = _fetch_with_providers(req(), (provider,))

    assert fetched.missing_count == 0
    assert fetched.session_coverage == "unknown"
    assert fetched.route["session_coverage"] == "unknown"
    assert "calendar" in fetched.route["coverage_note"]


@pytest.mark.unit
def test_xnys_weekend_has_verified_empty_calendar():
    weekend = DataRequest(
        Instrument("AAPL", "XNYS", InstrumentType.STOCK),
        Interval.DAY,
        datetime(2026, 6, 6, tzinfo=timezone.utc),
        datetime(2026, 6, 7, tzinfo=timezone.utc),
        Feed.TWELVE_DATA,
        Adjustment.RAW,
    )
    provider = Provider("TWELVE_DATA", Feed.TWELVE_DATA, result("TWELVE_DATA", Feed.TWELVE_DATA))

    fetched = _fetch_with_providers(weekend, (provider,))

    assert fetched.session_coverage == "verified"
    assert fetched.missing_count == 0

    assert fetched.route["methodology"] == "test-series-v1"
    assert fetched.route["freshness"] == "NOT_FETCHED"
    assert fetched.route["delayed"] is None
    assert fetched.route["stale"] is None
    assert fetched.route["fetched_at"] is None


@pytest.mark.unit
def test_unsupported_venue_never_claims_verified_calendar():
    request = DataRequest(
        Instrument("AAPL", "XNAS", InstrumentType.STOCK),
        Interval.DAY,
        datetime(2026, 6, 6, tzinfo=timezone.utc),
        datetime(2026, 6, 7, tzinfo=timezone.utc),
        Feed.TWELVE_DATA,
        Adjustment.RAW,
    )
    openings = (datetime(2026, 6, 6, 4, tzinfo=timezone.utc),)
    provider = Provider(
        "TWELVE_DATA", Feed.TWELVE_DATA, result("TWELVE_DATA", Feed.TWELVE_DATA), openings
    )

    outcome = _fetch_with_providers(request, (provider,))

    assert outcome.code == ProviderErrorCode.UNSUPPORTED_CAPABILITY.value


@pytest.mark.unit
def test_import_fetches_only_uncovered_verified_sessions(monkeypatch):
    openings = tuple(datetime(2026, 6, day, 4, tzinfo=timezone.utc) for day in (1, 2, 3))
    provider = Provider(
        "TWELVE_DATA",
        Feed.TWELVE_DATA,
        result("TWELVE_DATA", Feed.TWELVE_DATA),
        opens=openings,
        instrument=req().instrument,
    )
    calls = []
    monkeypatch.setattr(
        import_flow, "_persisted_candle_opens", lambda request, opens, provider_name: {opens[0]}
    )

    class RecordingProvider(Provider):
        def historical_bars(self, request):
            calls.append((request.start, request.end))
            return ProviderResult(
                (), ProviderProvenance(self.name, "AAPL", self.feed, Adjustment.RAW)
            )

    provider = RecordingProvider(
        provider.name, provider.feed, provider.outcome, openings, instrument=provider.instrument
    )
    fetched = _fetch_with_providers(req(), (provider,))

    assert calls == [
        (openings[1], min(openings[2] + timedelta(days=1), req().end)),
    ]
    assert fetched.session_coverage == "verified"
    assert fetched.missing_count == 2


@pytest.mark.unit
@pytest.mark.django_db
def test_import_refreshes_open_candle_but_preserves_closed_candle():
    from market_data.models import Candle as CandleModel, Instrument as InstrumentModel
    from market_data.service import MarketDataService

    openings = tuple(datetime(2026, 6, day, 4, tzinfo=timezone.utc) for day in (1, 2))
    instrument = InstrumentModel.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
        name="Apple",
        timezone="America/New_York",
    )
    common = {
        "instrument": instrument,
        "interval": "1D",
        "close_time": openings[0] + timedelta(days=1),
        "open": Decimal("1"),
        "high": Decimal("1"),
        "low": Decimal("1"),
        "close": Decimal("1"),
        "currency": "USD",
        "provider": "TWELVE_DATA",
        "provider_symbol": "AAPL",
        "feed": "twelve_data",
        "adjustment": "raw",
        "fetched_at": openings[0],
    }
    open_row = CandleModel.objects.create(**common, open_time=openings[0], is_closed=False)
    closed_row = CandleModel.objects.create(
        **{**common, "close_time": openings[1] + timedelta(days=1)},
        open_time=openings[1],
        is_closed=True,
    )
    provider = Provider(
        "TWELVE_DATA",
        Feed.TWELVE_DATA,
        result("TWELVE_DATA", Feed.TWELVE_DATA),
        opens=openings,
        instrument=req().instrument,
    )
    calls = []

    class RefreshProvider(Provider):
        def historical_bars(self, request):
            calls.append(request.start)
            return ProviderResult(
                (
                    Candle(
                        open_time=request.start,
                        close_time=request.start + timedelta(days=1),
                        open=Decimal("2"),
                        high=Decimal("2"),
                        low=Decimal("2"),
                        close=Decimal("2"),
                    ),
                ),
                ProviderProvenance(self.name, "AAPL", self.feed, Adjustment.RAW),
            )

    fetched = _fetch_with_providers(
        req(),
        (
            RefreshProvider(
                provider.name,
                provider.feed,
                provider.outcome,
                openings,
                instrument=provider.instrument,
            ),
        ),
    )
    assert calls == [openings[0]]
    MarketDataService().upsert_candles(instrument, "1D", fetched.result, preserve_closed=True)
    open_row.refresh_from_db()
    closed_row.refresh_from_db()
    assert open_row.close == Decimal("2")
    assert closed_row.close == Decimal("1")


@pytest.mark.unit
def test_gap_fetch_rejects_mismatched_page_before_combining_candles(monkeypatch):
    openings = tuple(datetime(2026, 6, day, 4, tzinfo=timezone.utc) for day in (1, 2, 3))
    monkeypatch.setattr(import_flow, "_persisted_candle_opens", lambda *_args, **_kw: {openings[1]})

    class ChangesFeed(Provider):
        def historical_bars(self, request):
            found = Feed.IEX if request.start == openings[0] else Feed.TWELVE_DATA
            return result(self.name, found)

    provider = ChangesFeed("TWELVE_DATA", Feed.TWELVE_DATA, None, openings, req().instrument)
    outcome = _fetch_with_providers(req(), (provider,))

    assert outcome.code == ProviderErrorCode.DATA_INCOMPATIBLE.value


@pytest.mark.unit
def test_empty_provider_result_with_unknown_calendar_is_typed_not_successful():
    provider = Provider("TWELVE_DATA", Feed.TWELVE_DATA, result("TWELVE_DATA", Feed.TWELVE_DATA))

    outcome = _fetch_with_providers(req(), (provider,))

    assert outcome.code == "UNSUPPORTED_CAPABILITY"


@pytest.mark.unit
def test_incompatible_unattempted_peer_cannot_erase_rate_limit_or_retry_after():
    primary = Provider(
        "TWELVE_DATA",
        Feed.TWELVE_DATA,
        ProviderError(
            ProviderErrorCode.RATE_LIMITED,
            "private failure",
            retry_after_seconds=28,
        ),
    )
    incompatible = Provider("ALPACA", Feed.IEX, result("ALPACA", Feed.IEX))

    outcome = _fetch_with_providers(req(), (primary, incompatible))

    assert outcome.code == "RATE_LIMITED"
    assert outcome.retry_after_seconds == 28
    assert outcome.fallback_decisions == (
        {"provider": "TWELVE_DATA", "error_code": "RATE_LIMITED"},
        {"provider": "ALPACA", "error_code": "DATA_INCOMPATIBLE"},
    )
