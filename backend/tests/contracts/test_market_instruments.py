import httpx
import pytest
from rest_framework.test import APIClient

from market_data import instrument_views
from market_data.providers.alpaca_assets import AlpacaAssetsAdapter
from market_data.models import Instrument, ProviderMapping

from .test_market_data_reads import assert_response_matches_schema

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


def asset(symbol, exchange="NASDAQ", status="active", asset_class="us_equity"):
    return {
        "symbol": symbol,
        "exchange": exchange,
        "class": asset_class,
        "status": status,
        "name": symbol,
    }


@pytest.fixture
def assets(monkeypatch, settings):
    requests = []
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True}
    entries = [
        asset("AAPL"),
        asset("SPY", "ARCA"),
        asset("AAPL.FAKE", status="inactive"),
        asset("BTC/USD", "CRYPTO", asset_class="crypto"),
        asset("OTC", "OTC"),
    ]

    def serve(request):
        requests.append(request)
        assert request.method == "GET"
        assert request.url.host == "paper-api.alpaca.markets"
        assert request.headers["APCA-API-KEY-ID"] == "test-key"
        assert request.headers["APCA-API-SECRET-KEY"] == "test-secret"
        if request.url.path == "/v2/assets":
            assert dict(request.url.params) == {
                "asset_class": "us_equity",
                "status": "active",
            }
            return httpx.Response(200, json=entries)
        symbol = request.url.path.removeprefix("/v2/assets/")
        match = next((entry for entry in entries if entry["symbol"] == symbol), None)
        return httpx.Response(200, json=match) if match else httpx.Response(404)

    adapter = AlpacaAssetsAdapter("test-key", "test-secret", transport=httpx.MockTransport(serve))
    monkeypatch.setattr(instrument_views, "_asset_catalog", lambda: adapter)
    return requests


@pytest.fixture
def mapped():
    item = Instrument.objects.create(
        ticker="AAPL",
        name="Apple Inc.",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
    )
    ProviderMapping.objects.create(
        instrument=item,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    return item


def test_search_uses_asset_catalog_and_preserves_known_subtype(mapped, assets):
    ProviderMapping.objects.create(
        instrument=mapped,
        provider="ALPACA",
        provider_symbol="AAPL.UNVERIFIED",
        venue="XNYS",
    )
    client = APIClient()
    reply = client.get("/api/v1/instruments/search", {"q": "aap", "limit": 1})
    assert reply.status_code == 200
    assert_response_matches_schema(client, "/api/v1/instruments/search", reply)
    assert [row["symbol"] for row in reply.data["results"]] == ["AAPL"]
    assert reply.data["results"][0]["exchange"] == "XNAS"
    assert reply.data["results"][0]["type"] == "STOCK"
    assert reply.data["results"][0]["asset_class"] == "us_equity"
    assert reply.data["results"][0]["status"] == "active"
    inactive = client.get("/api/v1/instruments/search", {"q": "AAPL."})
    assert inactive.data["results"] == []
    unverified = client.get("/api/v1/instruments/search", {"q": "SPY"})
    assert_response_matches_schema(client, "/api/v1/instruments/search", unverified)
    assert unverified.data["results"][0]["exchange"] == "ARCX"
    assert unverified.data["results"][0]["type"] == "US_EQUITY"
    assert (
        client.get("/api/v1/instruments/search", {"q": "SPY", "type": "ETF"}).data["results"] == []
    )
    assert client.get("/api/v1/instruments/search", {"q": "OTC"}).data["results"] == []
    assert len(assets) == 5
    out_of_range = client.get("/api/v1/instruments/search", {"q": "A", "limit": 1000})
    assert out_of_range.status_code == 400
    assert client.get("/api/v1/instruments/search", {"q": "missing"}).data["results"] == []


def test_register_reuses_verified_identity_and_refuses_unverified_metadata(mapped, assets):
    client = APIClient()
    data = {
        "provider": "ALPACA",
        "provider_symbol": "aapl",
        "exchange": "xnas",
        "type": "STOCK",
    }
    url = "/api/v1/instruments"
    for _ in range(2):
        response = client.post(url, data, format="json")
        assert response.status_code == 200
        assert response.data["id"] == str(mapped.id)
        assert response.data["provider_mapping"]["provider_symbol"] == "AAPL"

    assert_response_matches_schema(client, url, response, "post")

    for changes in (
        {"exchange": "XNYS"},
        {"type": "ETF"},
        {"provider_symbol": "ZZZ"},
        {"provider_symbol": "SPY", "exchange": "ARCX", "type": "ETF"},
    ):
        response = client.post(url, {**data, **changes}, format="json")
        assert response.status_code == 400
        assert response.data["type"] == "urn:traiding:error:unsupported-capability"
    assert Instrument.objects.count() == ProviderMapping.objects.count() == 1


def test_missing_configuration_and_provider_failures_are_safe(monkeypatch, settings):
    client = APIClient()
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": False}
    path = "/api/v1/instruments/search"
    response = client.get(path, {"q": "AAPL"})
    assert response.status_code == 503
    assert response.data["type"] == "urn:traiding:error:provider-not-configured"
    assert_response_matches_schema(client, path, response)

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True}
    for status, expected, code in [
        (429, 429, "rate-limited"),
        (403, 503, "authentication-failed"),
        (500, 503, "provider-unavailable"),
        (200, 503, "invalid-provider-response"),
    ]:
        adapter = AlpacaAssetsAdapter(
            "test-key",
            "test-secret",
            transport=httpx.MockTransport(
                lambda request: httpx.Response(status, content=b"test-secret")
            ),
        )
        monkeypatch.setattr(instrument_views, "_asset_catalog", lambda: adapter)
        response = client.get(path, {"q": "AAPL"})
        assert response.status_code == expected
        assert response.data["type"] == f"urn:traiding:error:{code}"
        assert b"test-secret" not in response.content
        assert_response_matches_schema(client, path, response)


@pytest.mark.parametrize(
    "reply",
    [
        asset("AAPL", status="inactive"),
        asset("AAPL", exchange="NYSE"),
        asset("APPL"),
        asset("AAPL", asset_class="crypto"),
    ],
)
def test_register_rechecks_existing_mapping_against_current_provider_metadata(
    mapped, monkeypatch, settings, reply
):
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True}
    adapter = AlpacaAssetsAdapter(
        "test-key",
        "test-secret",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=reply)),
    )
    monkeypatch.setattr(instrument_views, "_asset_catalog", lambda: adapter)
    response = APIClient().post(
        "/api/v1/instruments",
        {
            "provider": "ALPACA",
            "provider_symbol": "AAPL",
            "exchange": "XNAS",
            "type": "STOCK",
        },
        format="json",
    )
    assert response.status_code == 400
    assert response.data["type"] == "urn:traiding:error:unsupported-capability"
    assert ProviderMapping.objects.get(instrument=mapped).verification_status == "VERIFIED"


def test_rejects_non_asset_paths_and_never_follows_upstream_redirects(monkeypatch, settings):
    requests = []

    def serve(request):
        requests.append(request)
        return httpx.Response(
            307, headers={"Location": "https://paper-api.alpaca.markets/v2/orders"}
        )

    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True}
    adapter = AlpacaAssetsAdapter("test-key", "test-secret", transport=httpx.MockTransport(serve))
    monkeypatch.setattr(instrument_views, "_asset_catalog", lambda: adapter)
    client = APIClient()
    response = client.post(
        "/api/v1/instruments",
        {
            "provider": "ALPACA",
            "provider_symbol": "AAPL/../../orders",
            "exchange": "XNAS",
            "type": "STOCK",
        },
        format="json",
    )
    assert response.status_code == 400
    assert requests == []
    response = client.get("/api/v1/instruments/search", {"q": "AAPL"})
    assert response.status_code == 503
    assert [request.url.path for request in requests] == ["/v2/assets"]


def test_register_undifferentiated_us_equity_idempotently(assets):
    client = APIClient()
    url = "/api/v1/instruments"
    data = {
        "provider": "ALPACA",
        "provider_symbol": "aapl",
        "exchange": "xnas",
        "type": "US_EQUITY",
    }

    first, second = (client.post(url, data, format="json") for _ in range(2))
    assert first.status_code == second.status_code == 200
    assert first.data == second.data
    assert first.data["type"] == "US_EQUITY"
    assert first.data["provider_mapping"]["provider_symbol"] == "AAPL"
    assert_response_matches_schema(client, url, first, "post")
    assert Instrument.objects.count() == 1
    mapping = ProviderMapping.objects.get()
    assert mapping.verification_status == "VERIFIED"
    assert mapping.verified_at is not None


def test_preserves_verified_etf_without_creating_a_generic_duplicate(assets):
    instrument = Instrument.objects.create(
        ticker="SPY",
        name="SPDR S&P 500 ETF Trust",
        exchange="ARCX",
        currency="USD",
        instrument_type="ETF",
    )
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="SPY",
        venue="ARCX",
        verification_status="VERIFIED",
    )
    client = APIClient()
    reply = client.get("/api/v1/instruments/search", {"q": "SPY", "type": "ETF"})
    assert [row["type"] for row in reply.data["results"]] == ["ETF"]

    identity = {"provider": "ALPACA", "provider_symbol": "SPY", "exchange": "ARCX"}
    registered = client.post("/api/v1/instruments", {**identity, "type": "ETF"}, format="json")
    assert registered.status_code == 200
    assert registered.data["id"] == str(instrument.id)
    generic = client.post("/api/v1/instruments", {**identity, "type": "US_EQUITY"}, format="json")
    assert generic.status_code == 400
    assert generic.data["type"] == "urn:traiding:error:unsupported-capability"
    assert Instrument.objects.count() == ProviderMapping.objects.count() == 1
