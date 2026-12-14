from uuid import uuid4

import httpx
import pytest
from rest_framework.test import APIClient

from market_data import instrument_views
from market_data.models import Instrument, ProviderMapping
from market_data.providers.twelve_data import TwelveDataReadAdapter

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


@pytest.fixture
def discovery(monkeypatch, settings):
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": False, "TWELVE_DATA": True}
    seen = []

    def serve(request):
        seen.append(request)
        assert request.url.host == "api.twelvedata.com"
        assert request.url.path == "/symbol_search"
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": [
                    {
                        "symbol": "AAPL",
                        "instrument_name": "Apple Inc.",
                        "mic_code": venue,
                        "instrument_type": "Common Stock",
                        "currency": currency,
                        "exchange_timezone": zone,
                    }
                    for venue, currency, zone in (
                        ("XNAS", "USD", "America/New_York"),
                        ("XETR", "EUR", "Europe/Berlin"),
                    )
                ],
            },
        )

    adapter = TwelveDataReadAdapter(api_key="test-key", transport=httpx.MockTransport(serve))
    monkeypatch.setattr(instrument_views, "_twelve_catalog", lambda: adapter)
    return seen


def test_discovery_only_returns_selected_identity_and_does_not_imply_history(discovery):
    response = APIClient().get(
        "/api/v1/instruments/search",
        {
            "q": "Apple Inc",
            "provider": "TWELVE_DATA",
            "exchange": "XETR",
            "limit": 1,
        },
    )
    assert response.status_code == 200
    assert [
        (hit["exchange"], hit["currency"], hit["capability"]) for hit in response.data["results"]
    ] == [
        ("XETR", "EUR", "DISCOVERY_ONLY"),
    ]
    assert len(discovery) == 1


def test_registration_rechecks_identity_without_guessing_currency_or_exchange(discovery):
    client = APIClient()
    path = "/api/v1/instruments"
    base = {
        "provider": "TWELVE_DATA",
        "provider_symbol": "AAPL",
        "type": "STOCK",
        "exchange": "XETR",
    }
    assert (
        client.post(path, base, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())).status_code == 400
    )
    assert (
        client.post(
            path, {**base, "currency": "USD"}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
        ).status_code
        == 400
    )
    assert not Instrument.objects.exists()

    first = client.post(
        path, {**base, "currency": "EUR"}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
    )
    repeat = client.post(
        path, {**base, "currency": "EUR"}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
    )
    assert first.status_code == repeat.status_code == 200
    assert first.data == repeat.data
    assert first.data["timezone"] == "Europe/Berlin"
    assert ProviderMapping.objects.get().verification_status == "VERIFIED"


@pytest.mark.parametrize("registered_exchange", ["XNAS", "XNGS"])
def test_twelve_mapping_preserves_provider_mic_and_replays_same_registration(
    discovery, monkeypatch, registered_exchange
):
    from market_data.provider_port import InstrumentType
    from market_data.providers.twelve_data import DiscoveredInstrument

    entries = [
        DiscoveredInstrument(
            "AAPL", "Apple", "XNGS", "USD", "America/New_York", InstrumentType.STOCK
        ),
        DiscoveredInstrument("AAPL", "Apple", "XETR", "EUR", "Europe/Berlin", InstrumentType.STOCK),
    ]

    class Catalog:
        def search(self, symbol):
            discovery.append(symbol)
            return tuple(entries)

    monkeypatch.setattr(instrument_views, "_twelve_catalog", Catalog)
    existing = Instrument.objects.create(
        ticker="AAPL",
        name="Apple",
        exchange=registered_exchange,
        currency="USD",
        instrument_type="STOCK",
        timezone="America/New_York",
    )
    ProviderMapping.objects.create(
        instrument=existing,
        provider="ALPACA" if registered_exchange == "XNAS" else "TWELVE_DATA",
        provider_symbol="AAPL",
        venue=registered_exchange,
        verification_status="VERIFIED",
    )
    client = APIClient()
    path = "/api/v1/instruments"
    payload = {
        "provider": "TWELVE_DATA",
        "provider_symbol": "AAPL",
        "exchange": "XNGS",
        "currency": "USD",
        "type": "STOCK",
    }

    assert client.post(path, payload, format="json").status_code == 400
    key = str(uuid4())
    first = client.post(path, payload, format="json", HTTP_IDEMPOTENCY_KEY=key)
    assert first.status_code == 200
    assert first.data["id"] == str(existing.pk)
    assert first.data["exchange"] == registered_exchange
    assert first.data["provider_mapping"]["venue"] == "XNGS"
    assert first.data == client.post(path, payload, format="json", HTTP_IDEMPOTENCY_KEY=key).data
    conflicting = {**payload, "exchange": "XETR", "currency": "EUR"}
    assert (
        client.post(path, conflicting, format="json", HTTP_IDEMPOTENCY_KEY=key).status_code == 409
    )
    assert len(discovery) == 1
    separate = client.post(path, conflicting, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    assert separate.status_code == 200
    assert separate.data["id"] != str(existing.pk)
    assert Instrument.objects.count() == 2


@pytest.mark.parametrize("operation", ["search", "register"])
@pytest.mark.parametrize("known_reset", [True, False])
def test_discovery_and_registration_honor_quota_and_forward_retry_after(
    discovery, monkeypatch, operation, known_reset
):
    from datetime import timedelta

    from django.utils import timezone
    from market_data.models import SourceStatus
    from market_data.provider_port import ProviderError, ProviderErrorCode

    class RateLimitedCatalog:
        def search(self, symbol):
            discovery.append(symbol)
            raise ProviderError(
                ProviderErrorCode.RATE_LIMITED, "private upstream context", retry_after_seconds=21
            )

    monkeypatch.setattr(instrument_views, "_twelve_catalog", RateLimitedCatalog)
    if known_reset:
        now = timezone.now()
        SourceStatus.objects.create(
            provider="TWELVE_DATA",
            feed="twelve_data",
            quota_remaining=0,
            checked_at=now,
            quota_reset_at=now + timedelta(seconds=21),
        )
    client = APIClient()
    if operation == "search":
        response = client.get(
            "/api/v1/instruments/search", {"q": "AAPL", "provider": "TWELVE_DATA"}
        )
    else:
        response = client.post(
            "/api/v1/instruments",
            {
                "provider": "TWELVE_DATA",
                "provider_symbol": "AAPL",
                "exchange": "XNGS",
                "type": "STOCK",
                "currency": "USD",
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
    assert response.status_code == 429
    assert 0 < int(response["Retry-After"]) <= 21
    assert b"private upstream context" not in response.content
    assert discovery == ([] if known_reset else ["AAPL"])
    assert not Instrument.objects.exists()
