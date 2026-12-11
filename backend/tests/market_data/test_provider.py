from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from market_data.provider import (
    InvalidProviderData,
    MarketProviderError,
    NotConfigured,
    TwelveDataProvider,
    UnsupportedInterval,
)

pytestmark = pytest.mark.unit


def test_market_data_migrations_have_a_single_leaf():
    from django.db.migrations.loader import MigrationLoader

    assert MigrationLoader(None).detect_conflicts() == {}


def _twelve_provider(handler):
    return TwelveDataProvider(
        client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def _request_window() -> tuple[datetime, datetime]:
    return (
        datetime(2026, 12, 1, tzinfo=timezone.utc),
        datetime(2026, 12, 3, tzinfo=timezone.utc),
    )


def test_only_alpaca_and_twelve_data_are_available():
    from django.conf import settings

    assert settings.MARKET_DATA_PROVIDER_CHOICES == ("ALPACA", "TWELVE_DATA")


def test_twelve_data_missing_environment_credential_is_not_configured(monkeypatch):
    monkeypatch.delenv("TWELVE_DATA_API_KEY", raising=False)

    provider = TwelveDataProvider()

    assert provider.configured is False
    assert provider.capabilities().configured is False
    with pytest.raises(NotConfigured, match="not configured"):
        provider.search("AAPL")


def test_twelve_data_search_is_bounded_and_preserves_identity(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        assert "apikey" not in request.url.params
        assert request.headers["Authorization"] == "apikey test-key"
        assert request.url.params["symbol"] == "Microsoft"
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "symbol": "MSFT",
                        "instrument_name": "Microsoft",
                        "exchange": "NASDAQ",
                        "currency": "USD",
                        "instrument_type": "Common Stock",
                    },
                    {
                        "symbol": "MSFT.L",
                        "instrument_name": "Microsoft London",
                        "exchange": "LSE",
                        "currency": "GBP",
                        "instrument_type": "Common Stock",
                    },
                ]
            },
        )

    results = _twelve_provider(handler).search("Microsoft", limit=1)

    assert len(results) == 1
    assert results[0].symbol == "MSFT"
    assert results[0].exchange == "NASDAQ"
    assert results[0].currency == "USD"
    assert results[0].instrument_type == "STOCK"
    assert results[0].provider == "TWELVE_DATA"


def test_twelve_data_search_normalizes_supported_instrument_type_aliases(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {"symbol": "MSFT", "instrument_type": "Common Stock"},
                    {"symbol": "SPY", "instrument_type": "Exchange Traded Fund"},
                ]
            },
        )

    results = _twelve_provider(handler).search("Microsoft")

    assert [result.instrument_type for result in results] == ["STOCK", "ETF"]


def test_twelve_data_normalizes_candles_quote_and_fundamentals(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")
    requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.rsplit("/", 1)[-1]
        requests.append(endpoint)
        if endpoint == "time_series":
            return httpx.Response(
                200,
                json={
                    "meta": {"symbol": "AAPL", "exchange": "NASDAQ", "currency": "USD"},
                    "values": [
                        {
                            "datetime": "2026-12-01 14:30:00+00:00",
                            "open": "100",
                            "high": "110",
                            "low": "95",
                            "close": "105",
                            "volume": "1234",
                        }
                    ],
                },
            )
        if endpoint == "quote":
            return httpx.Response(
                200,
                json={
                    "symbol": "AAPL",
                    "price": "105.25",
                    "currency": "USD",
                    "datetime": "2026-12-08 14:30:00+00:00",
                    "exchange": "NASDAQ",
                },
            )
        return httpx.Response(
            200,
            json={
                "symbol": "AAPL",
                "exchange": "NASDAQ",
                "market_capitalization": "1000000",
                "trailing_pe": "-2.5",
                "sector": "Technology",
                "currency": "USD",
            },
        )

    provider = _twelve_provider(handler)
    start, end = _request_window()
    candles = provider.fetch_candles(symbol="AAPL", interval="1D", start=start, end=end)
    quote = provider.quote(symbol="AAPL")
    fundamentals = provider.fundamentals(symbol="AAPL")

    assert candles.exchange == "NASDAQ"
    assert candles.candles[0].close == 105
    assert candles.candles[0].open_time.tzinfo == timezone.utc
    assert quote.price == 105.25
    assert quote.as_of.tzinfo == timezone.utc
    assert fundamentals.values["market_capitalization"] == 1000000
    assert fundamentals.values["trailing_pe"] == -2.5
    assert fundamentals.exchange == "NASDAQ"
    assert requests == ["time_series", "quote", "statistics"]


@pytest.mark.parametrize("operation", ["quote", "fundamentals"])
def test_twelve_data_preserves_missing_snapshot_timestamp(monkeypatch, operation):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/quote"):
            return httpx.Response(
                200,
                json={
                    "symbol": "AAPL",
                    "price": "105.25",
                    "currency": "USD",
                    "exchange": "NASDAQ",
                },
            )
        return httpx.Response(
            200,
            json={"symbol": "AAPL", "exchange": "NASDAQ", "currency": "USD"},
        )

    provider = _twelve_provider(handler)

    snapshot = (
        provider.quote(symbol="AAPL")
        if operation == "quote"
        else provider.fundamentals(symbol="AAPL")
    )

    assert snapshot.as_of is None


@pytest.mark.parametrize("returned_symbol", ["MSFT", None])
@pytest.mark.parametrize("operation", ["candles", "quote", "fundamentals"])
def test_twelve_data_rejects_missing_or_mismatched_returned_symbol(
    monkeypatch, returned_symbol, operation
):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        endpoint = request.url.path.rsplit("/", 1)[-1]
        if endpoint == "time_series":
            return httpx.Response(
                200,
                json={
                    "meta": {
                        "symbol": returned_symbol,
                        "exchange": "NASDAQ",
                        "currency": "USD",
                    },
                    "values": [
                        {
                            "datetime": "2026-12-01 14:30:00+00:00",
                            "open": "100",
                            "high": "110",
                            "low": "95",
                            "close": "105",
                        }
                    ],
                },
            )
        if endpoint == "quote":
            return httpx.Response(
                200,
                json={
                    "symbol": returned_symbol,
                    "price": "105.25",
                    "currency": "USD",
                    "datetime": "2026-12-08 14:30:00+00:00",
                    "exchange": "NASDAQ",
                },
            )
        return httpx.Response(
            200,
            json={"symbol": returned_symbol, "currency": "USD", "exchange": "NASDAQ"},
        )

    provider = _twelve_provider(handler)
    start, end = _request_window()

    with pytest.raises(InvalidProviderData, match="identity"):
        if operation == "candles":
            provider.fetch_candles(symbol="AAPL", interval="1D", start=start, end=end)
        elif operation == "quote":
            provider.quote(symbol="AAPL")
        else:
            provider.fundamentals(symbol="AAPL")


@pytest.mark.parametrize(
    "metadata", [{"exchange": "", "currency": "USD"}, {"exchange": "NASDAQ", "currency": ""}]
)
def test_twelve_data_identity_rejects_missing_exchange_or_currency(monkeypatch, metadata):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/symbol_search"):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {
                            "symbol": "AAPL",
                            "instrument_name": "Apple",
                            "exchange": metadata["exchange"],
                            "currency": metadata["currency"],
                            "instrument_type": "Common Stock",
                        }
                    ]
                },
            )
        return httpx.Response(
            200,
            json={
                "meta": metadata,
                "values": [
                    {
                        "datetime": "2026-12-01 14:30:00+00:00",
                        "open": "100",
                        "high": "110",
                        "low": "95",
                        "close": "105",
                    }
                ],
            },
        )

    with pytest.raises(MarketProviderError, match="identity metadata"):
        _twelve_provider(handler).validate_identity(
            symbol="AAPL", exchange="NASDAQ", currency="USD", instrument_type="STOCK"
        )


def test_twelve_data_identity_rejects_wrong_provider_symbol_or_type(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "data": [
                    {
                        "symbol": "AAPL",
                        "instrument_name": "Apple",
                        "exchange": "NASDAQ",
                        "currency": "USD",
                        "instrument_type": "Common Stock",
                    }
                ]
            },
        )

    provider = _twelve_provider(handler)
    with pytest.raises(MarketProviderError, match="provider symbol"):
        provider.validate_identity(
            symbol="MSFT", exchange="NASDAQ", currency="USD", instrument_type="STOCK"
        )
    with pytest.raises(MarketProviderError, match="instrument type"):
        provider.validate_identity(
            symbol="AAPL", exchange="NASDAQ", currency="USD", instrument_type="ETF"
        )


def test_twelve_data_rejects_unsupported_interval_without_http_call(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("unsupported interval must not call the provider")

    start, end = _request_window()
    with pytest.raises(UnsupportedInterval, match="unsupported Twelve Data interval"):
        _twelve_provider(handler).fetch_candles(symbol="AAPL", interval="1M", start=start, end=end)


def test_negative_fundamental_remains_numeric(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "test-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "symbol": "AAPL",
                "exchange": "NASDAQ",
                "trailing_pe": "-2.5",
                "currency": "USD",
            },
        )

    fundamentals = _twelve_provider(handler).fundamentals(symbol="AAPL")

    assert isinstance(fundamentals.values["trailing_pe"], Decimal)
    assert fundamentals.values["trailing_pe"] == Decimal("-2.5")


def test_twelve_data_error_does_not_expose_api_key(monkeypatch):
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "secret-key")

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "error", "message": "bad secret-key"})

    with pytest.raises(MarketProviderError, match="provider request failed") as error:
        _twelve_provider(handler).quote(symbol="AAPL")

    assert "secret-key" not in str(error.value)
