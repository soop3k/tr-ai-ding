from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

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
from market_data.providers.alpaca import AlpacaStockHistoricalAdapter

pytestmark = pytest.mark.unit


def _request(**overrides):
    values = {
        "instrument": Instrument("AAPL", "XNAS", InstrumentType.STOCK),
        "interval": Interval.DAY,
        "start": datetime(2024, 1, 1, tzinfo=timezone.utc),
        "end": datetime(2024, 1, 10, tzinfo=timezone.utc),
        "feed": Feed.IEX,
        "adjustment": Adjustment.RAW,
        "limit": 10,
    }
    values.update(overrides)
    return DataRequest(**values)


def _bar(timestamp="2024-01-02T14:30:00Z", close="185.25"):
    return SimpleNamespace(
        timestamp=timestamp, open="184.0", high="186.0", low="183.5", close=close, volume=1234
    )


class FakeClient:
    def __init__(self, responses):
        self.responses = iter(responses)
        self.requests = []

    def get_stock_bars(self, request):
        self.requests.append(request)
        response = next(self.responses)
        if isinstance(response, BaseException):
            raise response
        return response


def test_normalization_is_deterministic_and_preserves_explicit_route():
    client = FakeClient(
        [
            SimpleNamespace(
                data={"AAPL": [_bar("2024-01-03T14:30:00+00:00"), _bar()]}, next_page_token=None
            )
        ]
    )
    adapter = AlpacaStockHistoricalAdapter(
        client=client, feed=Feed.IEX, request_factory=lambda request, token: token
    )

    result = adapter.historical_bars(_request())

    assert [c.open_time.isoformat() for c in result.candles] == [
        "2024-01-02T14:30:00+00:00",
        "2024-01-03T14:30:00+00:00",
    ]
    assert result.candles[0].close == Decimal("185.25")
    assert result.candles[0].close_time == datetime(2024, 1, 3, 14, 30, tzinfo=timezone.utc)
    assert result.provenance.feed is Feed.IEX
    assert result.provenance.adjustment is Adjustment.RAW


def test_pagination_passes_explicit_feed_adjustment_and_token():
    client = FakeClient(
        [
            SimpleNamespace(data={"AAPL": [_bar()]}, next_page_token="page-2"),
            SimpleNamespace(data={"AAPL": [_bar("2024-01-03T14:30:00Z")]}, next_page_token=None),
        ]
    )
    adapter = AlpacaStockHistoricalAdapter(
        client=client,
        feed=Feed.SIP,
        request_factory=lambda request, token: (request.feed, request.adjustment, token),
    )

    result = adapter.historical_bars(_request(feed=Feed.SIP, adjustment=Adjustment.ALL))

    assert result.request_count == 2
    assert client.requests == [
        (Feed.SIP, Adjustment.ALL, None),
        (Feed.SIP, Adjustment.ALL, "page-2"),
    ]


def test_rejects_bars_for_a_different_symbol():
    adapter = AlpacaStockHistoricalAdapter(
        client=FakeClient([SimpleNamespace(data={"MSFT": [_bar()]})]),
        feed=Feed.IEX,
        request_factory=lambda request, token: token,
    )
    request = _request(instrument=Instrument("AAPL", "XNAS", InstrumentType.US_EQUITY))

    with pytest.raises(ProviderError) as raised:
        adapter.historical_bars(request)

    assert raised.value.code is ProviderErrorCode.INVALID_PROVIDER_RESPONSE


@pytest.mark.parametrize(
    "status,code",
    [
        (401, ProviderErrorCode.AUTHENTICATION_FAILED),
        (429, ProviderErrorCode.RATE_LIMITED),
        (503, ProviderErrorCode.PROVIDER_UNAVAILABLE),
    ],
)
def test_provider_status_errors_are_translated(status, code):
    error = RuntimeError("authorization token=secret")
    error.status_code = status
    error.response = SimpleNamespace(headers={"Retry-After": "12"})
    adapter = AlpacaStockHistoricalAdapter(
        client=FakeClient([error]), feed=Feed.IEX, request_factory=lambda request, token: token
    )

    try:
        adapter.historical_bars(_request())
    except Exception as raised:
        error = raised
    else:
        pytest.fail("expected provider error")

    assert error.code is code
    if status == 429:
        assert error.retry_after_seconds == 12
    assert "secret" not in error.message


def test_timeout_and_malformed_payload_are_safe_errors():
    class ReadTimeout(Exception):
        pass

    adapter = AlpacaStockHistoricalAdapter(
        client=FakeClient([ReadTimeout("request timeout")]),
        feed=Feed.IEX,
        request_factory=lambda request, token: token,
    )
    try:
        adapter.historical_bars(_request())
    except Exception as raised:
        assert raised.code is ProviderErrorCode.PROVIDER_UNAVAILABLE

    malformed = AlpacaStockHistoricalAdapter(
        client=FakeClient(
            [
                SimpleNamespace(
                    data={"AAPL": [SimpleNamespace(timestamp="bad")]}, next_page_token=None
                )
            ]
        ),
        feed=Feed.IEX,
        request_factory=lambda request, token: token,
    )
    try:
        malformed.historical_bars(_request())
    except Exception as raised:
        assert raised.code is ProviderErrorCode.INVALID_PROVIDER_RESPONSE


def test_unsupported_adjustment_and_instrument_are_rejected_without_fetching():
    client = FakeClient([])
    adapter = AlpacaStockHistoricalAdapter(client=client, feed=Feed.IEX)
    with pytest.raises(Exception) as raised:
        adapter.historical_bars(_request(adjustment=Adjustment.ADJUSTED))
    assert raised.value.code is ProviderErrorCode.UNSUPPORTED_CAPABILITY
    with pytest.raises(Exception):
        adapter.historical_bars(_request(feed=Feed.SIP))
    assert not client.requests
