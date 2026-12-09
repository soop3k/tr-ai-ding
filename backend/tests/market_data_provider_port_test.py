from datetime import datetime, timezone
import pytest


from market_data.provider_port import (
    Adjustment,
    CapabilityError,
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
    validate_capability,
)


def request(**overrides):
    values = dict(
        instrument=Instrument(ticker="AAPL", exchange="XNAS", instrument_type=InstrumentType.STOCK),
        interval=Interval.DAY,
        start=datetime(2024, 1, 1, tzinfo=timezone.utc),
        end=datetime(2024, 1, 10, tzinfo=timezone.utc),
        feed=Feed.IEX,
        adjustment=Adjustment.RAW,
    )
    values.update(overrides)
    return DataRequest(**values)


def test_capability_accepts_supported_feed_and_adjustment():
    capability = ProviderCapability(
        provider="alpaca",
        instruments=(InstrumentType.STOCK,),
        intervals=(Interval.DAY,),
        feeds=(Feed.IEX,),
        adjustments=(Adjustment.RAW,),
    )
    assert validate_capability(request(), capability) is None


@pytest.mark.parametrize("field,value", [("feed", Feed.SIP), ("adjustment", Adjustment.ADJUSTED)])
def test_capability_rejects_unknown_or_incompatible_route(field, value):
    capability = ProviderCapability(
        provider="alpaca",
        instruments=(InstrumentType.STOCK,),
        intervals=(Interval.DAY,),
        feeds=(Feed.IEX,),
        adjustments=(Adjustment.RAW,),
    )
    with pytest.raises(CapabilityError) as raised:
        validate_capability(request(**{field: value}), capability)
    assert raised.value.code is ProviderErrorCode.DATA_INCOMPATIBLE


def test_request_rejects_unbounded_range_and_non_utc_dates():
    with pytest.raises(ValueError, match="maximum range"):
        request(end=datetime(2026, 1, 1, tzinfo=timezone.utc))
    with pytest.raises(ValueError, match="UTC"):
        request(start=datetime(2024, 1, 1))


def test_provider_error_sanitizes_credentials_and_bounds_detail():
    error = ProviderError.from_exception(
        ProviderErrorCode.PROVIDER_UNAVAILABLE,
        "Authorization: Bearer super-secret-token " + "x" * 500,
        provider="alpaca",
    )
    assert error.code is ProviderErrorCode.PROVIDER_UNAVAILABLE
    assert "super-secret" not in error.message
    assert "Bearer" not in error.message
    assert len(error.message) <= 256


def test_result_keeps_explicit_provenance():
    provenance = ProviderProvenance(
        provider="alpaca", provider_symbol="AAPL", feed=Feed.IEX, adjustment=Adjustment.RAW
    )
    result = ProviderResult(candles=(), provenance=provenance)
    assert result.provenance.feed is Feed.IEX
    assert result.provenance.provider_symbol == "AAPL"
