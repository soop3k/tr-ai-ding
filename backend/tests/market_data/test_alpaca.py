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

    def get_stock_latest_quote(self, request):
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


def test_latest_quote_uses_configured_feed_and_reports_bid_ask_midpoint():
    as_of = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)
    quote = SimpleNamespace(bid_price="99.90", ask_price="100.10", timestamp=as_of)
    client = FakeClient([{"AAPL": quote}])
    adapter = AlpacaStockHistoricalAdapter(client=client, feed=Feed.IEX)

    result = adapter.quote(symbol="AAPL")

    assert result.provider == "ALPACA"
    assert result.symbol == "AAPL"
    assert result.price == Decimal("100.00")
    assert result.bid == Decimal("99.90")
    assert result.ask == Decimal("100.10")
    assert result.as_of == as_of
    assert result.feed is Feed.IEX
    assert result.delayed is None
    assert client.requests[0].feed == "iex"


def test_latest_quote_without_two_sided_market_keeps_price_unavailable():
    quote = SimpleNamespace(bid_price="99.90", ask_price=None, timestamp=datetime.now(timezone.utc))
    adapter = AlpacaStockHistoricalAdapter(client=FakeClient([{"AAPL": quote}]), feed=Feed.IEX)
    assert adapter.quote(symbol="AAPL").price is None


def test_latest_quote_rejects_missing_symbol_and_translates_provider_errors():
    adapter = AlpacaStockHistoricalAdapter(client=FakeClient([{}]), feed=Feed.IEX)
    with pytest.raises(ProviderError) as raised:
        adapter.quote(symbol="AAPL")
    assert raised.value.code is ProviderErrorCode.INVALID_PROVIDER_RESPONSE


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
        sip_entitlement_verified=True,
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
    with pytest.raises(ProviderError) as timeout:
        adapter.historical_bars(_request())
    assert timeout.value.code is ProviderErrorCode.PROVIDER_UNAVAILABLE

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
    with pytest.raises(ProviderError) as invalid:
        malformed.historical_bars(_request())
    assert invalid.value.code is ProviderErrorCode.INVALID_PROVIDER_RESPONSE


def test_unsupported_adjustment_and_instrument_are_rejected_without_fetching():
    client = FakeClient([])
    adapter = AlpacaStockHistoricalAdapter(client=client, feed=Feed.IEX)
    with pytest.raises(Exception) as raised:
        adapter.historical_bars(_request(adjustment=Adjustment.ADJUSTED))
    assert raised.value.code is ProviderErrorCode.UNSUPPORTED_CAPABILITY
    with pytest.raises(Exception):
        adapter.historical_bars(_request(feed=Feed.SIP))
    assert not client.requests


def test_configured_alpaca_credentials_alone_do_not_advertise_sip(monkeypatch):
    adapter = AlpacaStockHistoricalAdapter(
        api_key="configured-key",
        api_secret="configured-secret",
        feed=Feed.SIP,
        client=FakeClient([]),
    )
    monkeypatch.setattr(adapter, "_sip_entitlement_is_verified", lambda: False)

    capability = adapter.capabilities()[0]

    assert capability.configured
    assert Feed.IEX in capability.feeds
    assert Feed.SIP not in capability.feeds
    with pytest.raises(ProviderError) as raised:
        adapter.historical_bars(_request(feed=Feed.SIP))
    assert raised.value.code is ProviderErrorCode.DATA_INCOMPATIBLE


@pytest.mark.django_db
def test_sip_source_probe_uses_latest_quote_instead_of_entitlement_gated_history(
    settings, monkeypatch
):
    from market_data.source_test_flow import _probe

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": False}
    settings.MARKET_DATA_ALPACA_FEED = "sip"
    settings.MARKET_DATA_SOURCE_PROBES = {"ALPACA": "NVDA:XNAS:STOCK"}
    seen = []

    def latest(self, *, symbol):
        seen.append((self._feed, symbol))
        from market_data.provider_port import QuoteSnapshot

        return QuoteSnapshot(
            "ALPACA",
            symbol,
            "USD",
            datetime(2026, 12, 10, tzinfo=timezone.utc),
            Decimal("100"),
            Feed.SIP,
        )

    monkeypatch.setattr(AlpacaStockHistoricalAdapter, "quote", latest)
    monkeypatch.setattr(
        AlpacaStockHistoricalAdapter, "_sip_entitlement_is_verified", staticmethod(lambda: False)
    )
    observation = _probe(Feed.SIP)

    assert observation.error_code is None
    assert observation.capability().get("latest_quote_entitlement_verified") is True
    assert seen == [(Feed.SIP, "NVDA")]


def test_alpaca_transport_error_never_exposes_arbitrary_sdk_message():
    error = AlpacaStockHistoricalAdapter._translate_error(TimeoutError("fixture-private-value"))

    assert error.code == ProviderErrorCode.PROVIDER_UNAVAILABLE
    assert "fixture-private-value" not in str(error)


def test_historical_range_preserves_open_bars_and_filters_exclusive_end():
    from datetime import timedelta

    now = datetime.now(timezone.utc)
    opening = now - timedelta(minutes=2)
    end = now - timedelta(minutes=1)
    response = SimpleNamespace(data={"AAPL": [_bar(opening.isoformat()), _bar(end.isoformat())]})
    adapter = AlpacaStockHistoricalAdapter(client=FakeClient([response]))
    request = _request(start=opening, end=end, interval=Interval.MINUTE_5)

    result = adapter.historical_bars(request)

    assert len(result.candles) == 1
    assert result.candles[0].open_time == opening
    assert not result.candles[0].is_closed
    assert "OPEN_CANDLE" in result.candles[0].quality_flags


@pytest.mark.django_db
def test_source_test_does_not_probe_or_extend_known_zero_quota(settings, monkeypatch):
    from datetime import timedelta

    from market_data.models import SourceStatus
    from market_data import source_test_flow

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": False}
    settings.MARKET_DATA_ALPACA_FEED = "iex"
    now = datetime.now(timezone.utc)
    prior = SourceStatus.objects.create(
        provider="ALPACA",
        market="US",
        feed="iex",
        quota_remaining=0,
        checked_at=now,
        quota_reset_at=now + timedelta(seconds=30),
    )
    monkeypatch.setattr(
        source_test_flow,
        "_probe_historical",
        lambda *_args: pytest.fail("unexpected provider call"),
    )

    result = source_test_flow._probe(Feed.IEX)
    assert result.error_code == ProviderErrorCode.RATE_LIMITED.value
    assert result.retry_after_seconds is not None
    assert 0 < result.retry_after_seconds <= 30
    source_test_flow.persist_source_observation(result)
    prior.refresh_from_db()
    assert prior.quota_reset_at == now + timedelta(seconds=30)
    assert prior.checked_at == now
