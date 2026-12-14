import json
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from market_data.models import Instrument, ProviderMapping

from .test_market_data_reads import assert_response_matches_schema

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


@pytest.fixture
def mapped(settings):
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": False}
    item = Instrument.objects.create(
        ticker="AAPL", name="Apple Inc.", exchange="XNAS", currency="USD", instrument_type="STOCK"
    )
    ProviderMapping.objects.create(
        instrument=item,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    return item


def test_bounded_alpaca_search_uses_verified_identity_without_trading_api(mapped):
    ProviderMapping.objects.create(
        instrument=mapped, provider="ALPACA", provider_symbol="AAPL.UNVERIFIED", venue="XNYS"
    )
    client = APIClient()
    reply = client.get("/api/v1/instruments/search", {"q": "Apple Inc", "limit": 1})
    assert reply.status_code == 200
    assert_response_matches_schema(client, "/api/v1/instruments/search", reply)
    assert [(hit["symbol"], hit["exchange"], hit["type"]) for hit in reply.data["results"]] == [
        ("AAPL", "XNAS", "STOCK")
    ]
    assert client.get("/api/v1/instruments/search", {"q": "AAPL", "exchange": "XNYS"}).data == {
        "results": []
    }
    assert client.get("/api/v1/instruments/search", {"q": "A", "limit": 1000}).status_code == 400


@pytest.mark.parametrize("configured", [True, False])
def test_unconfigured_discovery_never_constructs_adapter(configured, monkeypatch, settings):
    from market_data import instrument_views

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": configured, "TWELVE_DATA": False}
    monkeypatch.setattr(instrument_views, "_twelve_catalog", lambda: pytest.fail("unexpected call"))
    client = APIClient()
    response = client.get("/api/v1/instruments/search", {"q": "AAPL", "provider": "TWELVE_DATA"})
    assert response.status_code == 503
    assert response.data["type"] == "urn:traiding:error:provider-not-configured"


def test_register_reuses_verified_alpaca_mapping_and_refuses_unverified_identity(mapped):
    client = APIClient()
    data = {"provider": "ALPACA", "provider_symbol": "aapl", "exchange": "xnas", "type": "STOCK"}
    url = "/api/v1/instruments"
    for _ in range(2):
        response = client.post(url, data, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        assert response.status_code == 200
        assert response.data["id"] == str(mapped.pk)
    assert_response_matches_schema(client, url, response, "post")
    for changes in ({"exchange": "XNYS"}, {"type": "ETF"}, {"provider_symbol": "ZZZ"}):
        response = client.post(
            url, {**data, **changes}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
        )
        assert response.status_code == 400
        assert response.data["type"] == "urn:traiding:error:unsupported-capability"
    assert Instrument.objects.count() == ProviderMapping.objects.count() == 1


@pytest.mark.parametrize(
    ("symbol", "venue", "kind", "catalog"),
    [
        ("CUSTOM", "XNAS", "STOCK", False),
        ("DYNAMIC", "XNAS", "STOCK", True),
        ("FUND", "ARCX", "ETF", True),
    ],
)
def test_empty_database_can_discover_and_verify_a_selected_alpaca_listing(
    settings, monkeypatch, symbol, venue, kind, catalog
):
    from datetime import timedelta, timezone
    from decimal import Decimal
    from types import SimpleNamespace

    from market_data import instrument_views
    from market_data.provider_port import InstrumentType
    from market_data.providers.alpaca import AlpacaStockHistoricalAdapter
    from market_data.providers.twelve_data import DiscoveredInstrument

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": catalog}
    listing = DiscoveredInstrument(
        symbol,
        "Example listing",
        "XNGS" if venue == "XNAS" else venue,
        "USD",
        "America/New_York",
        InstrumentType(kind),
    )
    if catalog:
        monkeypatch.setattr(instrument_views, "_search_twelve", lambda _query: (listing,))
    else:
        settings.MARKET_DATA_ALPACA_LISTINGS = json.dumps(
            [
                {
                    "symbol": symbol,
                    "name": listing.name,
                    "exchange": venue,
                    "currency": listing.currency,
                    "timezone": listing.timezone,
                    "instrument_type": kind,
                },
            ]
        )
    seen = []

    class MarketDataClient:
        def get_stock_bars(self, request):
            seen.append(request)
            assert request.symbol_or_symbols in (symbol, [symbol])
            assert request.feed == "iex"
            assert request.limit == 1
            return {
                symbol: [
                    SimpleNamespace(
                        timestamp=request.start.replace(tzinfo=timezone.utc) + timedelta(days=1),
                        open="100",
                        high="105",
                        low="98",
                        close=Decimal("101"),
                        volume=100,
                    )
                ]
            }

    monkeypatch.setattr(
        instrument_views,
        "_alpaca_market_data",
        lambda: AlpacaStockHistoricalAdapter(client=MarketDataClient()),
        raising=False,
    )
    client = APIClient()
    reply = client.get("/api/v1/instruments/search", {"q": symbol})
    assert [
        (hit["symbol"], hit["exchange"], hit["type"], hit["capability"])
        for hit in reply.data["results"]
    ] == [
        (symbol, venue, kind, "DISCOVERY_ONLY"),
    ]
    assert not Instrument.objects.exists() and not seen
    req = {"provider": "ALPACA", "provider_symbol": symbol, "exchange": venue, "type": kind}
    for mismatch in ({"exchange": "XASE"}, {"currency": "EUR"}):
        assert (
            client.post(
                "/api/v1/instruments",
                {**req, **mismatch},
                format="json",
                HTTP_IDEMPOTENCY_KEY=str(uuid4()),
            ).status_code
            == 400
        )
    assert not Instrument.objects.exists() and not seen
    key = str(uuid4())
    selected = client.post("/api/v1/instruments", req, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert selected.status_code == 200
    assert selected.data["ticker"] == symbol
    assert ProviderMapping.objects.get().verification_status == "VERIFIED"
    assert (
        client.post("/api/v1/instruments", req, format="json", HTTP_IDEMPOTENCY_KEY=key).data
        == selected.data
    )
    assert len(seen) == 1
