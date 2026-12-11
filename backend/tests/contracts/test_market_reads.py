from datetime import datetime, timezone
from decimal import Decimal

import pytest
from django.test import override_settings
from rest_framework.test import APIClient

from market_data.models import Instrument, ProviderMapping
from market_data.provider_port import Feed, FundamentalsSnapshot, QuoteSnapshot

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


class FakeReadProvider:
    name = "TWELVE_DATA"

    def __init__(self, *, price=Decimal("123.45"), values=None):
        self.price = price
        self.values = values or {
            "market_capitalization": Decimal("9000000"),
            "sector": "Technology",
            "industry": None,
        }
        self.as_of = datetime(2026, 12, 10, 15, 30, tzinfo=timezone.utc)

    def quote(self, *, symbol, venue):
        return QuoteSnapshot(
            self.name,
            symbol,
            "USD",
            self.as_of,
            self.price,
            Feed.TWELVE_DATA,
            delayed=True,
            exchange="XNGS",
        )

    def fundamentals(self, *, symbol, venue, currency):
        return FundamentalsSnapshot(
            self.name, symbol, "USD", self.as_of, self.values, {}, Feed.TWELVE_DATA, "XNGS"
        )


@pytest.fixture
def instrument():
    instrument = Instrument.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
        name="Apple",
        timezone="America/New_York",
    )
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="TWELVE_DATA",
        provider_symbol="AAPL",
        venue="XNGS",
        verification_status="VERIFIED",
        verified_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    return instrument


def test_fundamentals_returns_available_and_missing_fields_with_verified_provenance(
    instrument, monkeypatch
):
    from market_data import read_views

    monkeypatch.setattr(
        read_views, "provider_for", lambda provider, operation="quote": FakeReadProvider()
    )
    response = APIClient().get(
        f"/api/v1/instruments/{instrument.pk}/fundamentals?provider=TWELVE_DATA"
    )

    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert response.data["source"] == "TWELVE_DATA"
    assert response.data["methodology"] == "PROVIDER_REPORTED_FUNDAMENTALS"
    assert response.data["as_of"] == "2026-12-10T15:30:00Z"
    assert response.data["provider_symbol"] == "AAPL"
    assert response.data["provider_venue"] == "XNGS"
    assert response.data["values"] == {
        "market_cap": "9000000",
        "sector": "Technology",
        "industry": None,
    }
    assert response.data["field_availability"] == {
        "market_cap": "AVAILABLE",
        "sector": "AVAILABLE",
        "industry": "MISSING",
    }


def test_twelve_data_fundamentals_reject_exchange_mismatch(instrument, monkeypatch):
    from market_data import read_views

    adapter = FakeReadProvider()
    adapter.fundamentals = lambda *, symbol, venue, currency: FundamentalsSnapshot(
        adapter.name, symbol, "USD", adapter.as_of, adapter.values, {}, Feed.TWELVE_DATA, "NYSE"
    )
    monkeypatch.setattr(read_views, "provider_for", lambda name, operation="quote": adapter)

    response = APIClient().get(
        f"/api/v1/instruments/{instrument.pk}/fundamentals?provider=TWELVE_DATA"
    )

    assert response.status_code == 422
    schema = APIClient().get("/api/schema/").data
    assert "/api/v1/instruments/{instrument_id}/fundamentals" in schema["paths"]
    assert (
        schema["paths"]["/api/v1/instruments/{instrument_id}/fundamentals"]["get"]["responses"][
            "200"
        ]["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/MarketFundamentals"
    )


def test_quote_uses_explicit_provider_and_keeps_canonical_and_provider_venue_distinct(
    instrument, monkeypatch
):
    from market_data import read_views

    monkeypatch.setattr(
        read_views, "provider_for", lambda provider, operation="quote": FakeReadProvider()
    )
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=TWELVE_DATA")
    assert response.status_code == 200
    assert response.data["price"] == "123.45"
    assert response.data["exchange"] == "XNAS"
    assert response.data["provider_venue"] == "XNGS"
    assert response.data["feed"] == "twelve_data"
    assert response.data["freshness"] == "STALE"
    assert response.data["field_availability"] == {
        "price": "AVAILABLE",
        "bid": "MISSING",
        "ask": "MISSING",
    }


@override_settings(
    MARKET_DATA_PROVIDER_CONFIGURED={"ALPACA": True, "TWELVE_DATA": True},
    MARKET_DATA_TWELVE_DATA_API_KEY="test-key",
)
def test_twelve_data_default_reads_use_verified_mapping_and_real_normalization(
    instrument, monkeypatch
):
    import httpx

    from market_data import quote_service
    from market_data.providers.twelve_data import TwelveDataReadAdapter

    calls = []

    def serve(request):
        calls.append(request.url.path)
        assert request.url.params["mic_code"] == "XNGS"
        identity = {"symbol": "AAPL", "mic_code": "XNGS", "currency": "USD"}
        payload = {
            "/quote": {**identity, "last_quote_at": 1764862200, "close": "123.45"},
            "/statistics": {
                "meta": identity,
                "statistics": {"valuations_metrics": {"market_capitalization": 9000000}},
            },
            "/profile": {**identity, "sector": "Technology"},
        }[request.url.path]
        return httpx.Response(200, json=payload)

    monkeypatch.setattr(
        quote_service,
        "TwelveDataReadAdapter",
        lambda **kwargs: TwelveDataReadAdapter(**kwargs, transport=httpx.MockTransport(serve)),
    )
    client = APIClient()
    quote = client.get(f"/api/v1/instruments/{instrument.pk}/quote")
    fundamentals = client.get(f"/api/v1/instruments/{instrument.pk}/fundamentals")

    assert quote.status_code == fundamentals.status_code == 200
    assert quote.data["feed"] == "twelve_data"
    assert quote.data["source"] == "TWELVE_DATA"
    assert fundamentals.data["feed"] == "twelve_data"
    assert fundamentals.data["provider_venue"] == "XNGS"
    assert fundamentals.data["field_provenance"] == {
        "market_cap": {"source": "TWELVE_DATA", "endpoint": "STATISTICS", "as_of": None},
        "sector": {"source": "TWELVE_DATA", "endpoint": "PROFILE", "as_of": None},
    }
    assert calls == ["/quote", "/statistics", "/profile"]


def test_alpaca_quote_route_uses_iex_and_preserves_quote_provenance(instrument, monkeypatch):
    from market_data import read_views
    from market_data.provider_port import Feed
    from market_data.providers.alpaca import AlpacaStockHistoricalAdapter

    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status="VERIFIED",
        verified_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
    )
    observed_at = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)

    class Client:
        def get_stock_latest_quote(self, request):
            assert request.feed.value == "iex"
            return {
                "AAPL": type(
                    "Quote",
                    (),
                    {
                        "timestamp": observed_at,
                        "bid_price": "99.90",
                        "ask_price": "100.10",
                    },
                )()
            }

    adapter = AlpacaStockHistoricalAdapter(client=Client(), feed=Feed.IEX)
    monkeypatch.setattr(read_views, "provider_for", lambda provider, operation: adapter)
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=ALPACA")

    assert response.status_code == 200
    assert response.data["source"] == "ALPACA"
    assert response.data["feed"] == "iex"
    assert response.data["price_basis"] == "BID_ASK_MIDPOINT"
    assert response.data["price"] == "100.00"
    assert response.data["bid"] == "99.90"
    assert response.data["ask"] == "100.10"
    assert response.data["as_of"] == "2026-12-11T15:00:00Z"
    assert response.data["delayed"] is None


def test_configured_sip_quote_requires_verified_entitlement(instrument, monkeypatch):
    from market_data import read_views
    from market_data.provider_port import Feed
    from market_data.providers.alpaca import AlpacaStockHistoricalAdapter

    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status="VERIFIED",
    )

    class Client:
        def get_stock_latest_quote(self, request):
            raise AssertionError("unverified SIP quote must not reach provider")

    monkeypatch.setattr(
        AlpacaStockHistoricalAdapter, "_sip_entitlement_is_verified", staticmethod(lambda: False)
    )
    adapter = AlpacaStockHistoricalAdapter(client=Client(), feed=Feed.SIP)
    monkeypatch.setattr(read_views, "provider_for", lambda provider, operation: adapter)

    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=ALPACA")

    assert response.status_code == 422


def test_verified_sip_quote_is_allowed(instrument, monkeypatch):
    from market_data import read_views
    from market_data.provider_port import Feed
    from market_data.providers.alpaca import AlpacaStockHistoricalAdapter

    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status="VERIFIED",
    )
    observed_at = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)

    class Client:
        def get_stock_latest_quote(self, request):
            assert request.feed.value == "sip"
            return {
                "AAPL": type(
                    "Quote", (), {"timestamp": observed_at, "bid_price": "99", "ask_price": "101"}
                )()
            }

    monkeypatch.setattr(
        AlpacaStockHistoricalAdapter, "_sip_entitlement_is_verified", staticmethod(lambda: True)
    )
    adapter = AlpacaStockHistoricalAdapter(client=Client(), feed=Feed.SIP)
    monkeypatch.setattr(read_views, "provider_for", lambda provider, operation: adapter)

    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=ALPACA")

    assert response.status_code == 200
    assert response.data["feed"] == "sip"


def test_unverified_provider_mapping_returns_typed_unsupported_without_call(
    instrument, monkeypatch
):
    from market_data import read_views

    ProviderMapping.objects.filter(instrument=instrument).update(verification_status="UNVERIFIED")
    monkeypatch.setattr(
        read_views, "provider_for", lambda provider, operation="quote": FakeReadProvider()
    )
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=TWELVE_DATA")
    assert response.status_code == 422
    assert response.data["type"] == "urn:traiding:error:unsupported-capability"


@override_settings(MARKET_DATA_PROVIDER_CONFIGURED={"ALPACA": True, "TWELVE_DATA": False})
def test_alpaca_fundamentals_are_typed_unsupported_when_configured(instrument):
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/fundamentals?provider=ALPACA")
    assert response.status_code == 422
    assert response.data["type"] == "urn:traiding:error:unsupported-capability"


def test_unknown_provider_is_problem_details(instrument):
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=UNKNOWN")
    assert response.status_code == 400
    assert response["Content-Type"] == "application/problem+json"


@pytest.mark.contract
@pytest.mark.parametrize(
    ("code", "status"),
    [("PROVIDER_UNAVAILABLE", 503), ("RATE_LIMITED", 429), ("INVALID_PROVIDER_RESPONSE", 503)],
)
def test_normalized_provider_failures_are_sanitized_problem_details(
    instrument, monkeypatch, code, status
):
    from market_data import read_views
    from market_data.provider_port import ProviderError, ProviderErrorCode

    class FailedProvider:
        def quote(self, *, symbol, venue):
            raise ProviderError(ProviderErrorCode(code), "upstream-private-token")

    monkeypatch.setattr(read_views, "provider_for", lambda provider, operation: FailedProvider())
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=TWELVE_DATA")

    assert response.status_code == status
    assert response["Content-Type"] == "application/problem+json"
    assert b"upstream-private-token" not in response.content


@pytest.mark.contract
def test_fundamentals_without_source_timestamp_are_not_reported_fresh(instrument, monkeypatch):
    from market_data import read_views

    adapter = FakeReadProvider()
    adapter.as_of = None
    monkeypatch.setattr(read_views, "provider_for", lambda provider, operation: adapter)
    response = APIClient().get(
        f"/api/v1/instruments/{instrument.pk}/fundamentals?provider=TWELVE_DATA"
    )

    assert response.status_code == 200
    assert response.data["as_of"] is None
    assert response.data["freshness"] == "UNKNOWN"


@override_settings(MARKET_DATA_PROVIDER_CONFIGURED={"ALPACA": False, "TWELVE_DATA": True})
def test_source_quota_observation_rejects_read_until_upstream_reset(instrument, monkeypatch):
    from datetime import timedelta

    from market_data import quote_service
    from market_data.models import SourceStatus
    from django.utils import timezone as django_timezone

    now = django_timezone.now()
    SourceStatus.objects.create(
        provider="TWELVE_DATA",
        feed="twelve_data",
        quota_remaining=0,
        checked_at=now,
        quota_reset_at=now + timedelta(seconds=20),
    )
    monkeypatch.setattr(
        quote_service, "TwelveDataReadAdapter", lambda **_: pytest.fail("quota gate did not hold")
    )
    response = APIClient().get(f"/api/v1/instruments/{instrument.pk}/quote?provider=TWELVE_DATA")
    assert response.status_code == 429
    assert 0 < int(response["Retry-After"]) <= 20
