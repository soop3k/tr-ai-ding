from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from market_data.provider_port import (
    Adjustment,
    DataRequest,
    Feed,
    Instrument,
    InstrumentType,
    Interval,
    ProviderError,
    ProviderErrorCode,
)


def request():
    return DataRequest(
        Instrument("AAPL", "XNGS", InstrumentType.STOCK),
        Interval.DAY,
        datetime(2026, 6, 1, tzinfo=timezone.utc),
        datetime(2026, 6, 4, tzinfo=timezone.utc),
        Feed.TWELVE_DATA,
        Adjustment.RAW,
    )


def adapter(handler, key="test-key"):
    from market_data.providers.twelve_data import TwelveDataAdapter

    return TwelveDataAdapter(
        api_key=key,
        transport=httpx.MockTransport(handler),
        clock=lambda: datetime(2026, 6, 5, tzinfo=timezone.utc),
    )


@pytest.mark.unit
def test_normalized_daily_candle_uses_exchange_date_and_distinct_feed():
    def handle(http_request):
        assert http_request.url.host == "api.twelvedata.com"
        assert http_request.url.params["mic_code"] == "XNGS"
        assert http_request.url.params["adjust"] == "none"
        assert "apikey" not in http_request.url.params
        assert http_request.headers["Authorization"] == "apikey test-key"
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "meta": {
                    "symbol": "AAPL",
                    "mic_code": "XNGS",
                    "currency": "USD",
                    "exchange_timezone": "America/New_York",
                    "interval": "1day",
                },
                "values": [
                    {
                        "datetime": "2026-06-02",
                        "open": "100",
                        "high": "104",
                        "low": "99",
                        "close": "102.50",
                        "volume": "50",
                    }
                ],
            },
        )

    fetched = adapter(handle).historical_bars(request())
    assert fetched.provenance.feed == Feed.TWELVE_DATA
    assert fetched.provenance.provider_symbol == "AAPL"
    assert fetched.candles[0].close == Decimal("102.50")
    assert fetched.candles[0].open_time == datetime(2026, 6, 2, 4, tzinfo=timezone.utc)
    assert "SESSION_UNKNOWN" in fetched.candles[0].quality_flags


@pytest.mark.unit
@pytest.mark.parametrize(
    ("response_status", "body", "error"),
    [
        (
            200,
            {"status": "error", "code": 401, "message": "test-key"},
            ProviderErrorCode.AUTHENTICATION_FAILED,
        ),
        (429, {}, ProviderErrorCode.RATE_LIMITED),
        (403, {}, ProviderErrorCode.UNSUPPORTED_CAPABILITY),
        (200, {"status": "ok", "values": "bad"}, ProviderErrorCode.INVALID_PROVIDER_RESPONSE),
        (503, {}, ProviderErrorCode.PROVIDER_UNAVAILABLE),
    ],
)
def test_errors_never_expose_provider_payload(response_status, body, error):
    with pytest.raises(ProviderError) as raised:
        adapter(lambda _: httpx.Response(response_status, json=body)).historical_bars(request())
    assert raised.value.code == error
    assert "test-key" not in repr(raised.value)


@pytest.mark.unit
def test_timeout_and_unconfigured_never_return_success():
    def time_out(http_request):
        raise httpx.ReadTimeout("test-key", request=http_request)

    with pytest.raises(ProviderError) as raised:
        adapter(time_out).historical_bars(request())
    assert raised.value.code == ProviderErrorCode.PROVIDER_UNAVAILABLE
    assert "test-key" not in repr(raised.value)

    def unexpected_call(_):
        pytest.fail("unconfigured provider attempted a network call")

    with pytest.raises(ProviderError) as raised:
        adapter(unexpected_call, key="").historical_bars(request())
    assert raised.value.code == ProviderErrorCode.AUTHENTICATION_FAILED
