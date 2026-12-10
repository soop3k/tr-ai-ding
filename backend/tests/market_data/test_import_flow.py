from datetime import datetime, timezone

import pytest

from market_data.import_flow import _fetch_with_providers
from market_data.provider_port import (
    Adjustment,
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
    def __init__(self, name, feed, outcome, opens=()):
        self.name, self.feed, self.outcome, self.opens = name, feed, outcome, opens

    def capabilities(self):
        return (
            ProviderCapability(
                provider=self.name,
                instruments=(InstrumentType.STOCK,),
                intervals=(Interval.DAY,),
                feeds=(self.feed,),
                adjustments=(Adjustment.RAW,),
                provider_symbol="AAPL",
                session_opens=self.opens,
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
    primary = Provider("FIRST", Feed.TWELVE_DATA, unavailable)
    fallback = Provider("SECOND", Feed.TWELVE_DATA, result("SECOND", Feed.TWELVE_DATA))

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
def test_import_counts_missing_bars_only_against_verified_session_opens():
    openings = tuple(datetime(2026, 6, day, 4, tzinfo=timezone.utc) for day in (1, 2, 3))
    provider = Provider(
        "TWELVE_DATA", Feed.TWELVE_DATA, result("TWELVE_DATA", Feed.TWELVE_DATA), opens=openings
    )

    fetched = _fetch_with_providers(req(), (provider,))

    assert fetched.missing_count == 3
