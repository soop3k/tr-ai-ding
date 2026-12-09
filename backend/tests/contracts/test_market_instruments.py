import pytest
from rest_framework.test import APIClient

from market_data.models import Instrument, ProviderMapping

from .test_market_data_reads import assert_response_matches_schema

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


@pytest.fixture
def mapped():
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


def test_search_returns_bounded_verified_identities_only(mapped):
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
    out_of_range = client.get("/api/v1/instruments/search", {"q": "A", "limit": 1000})
    assert out_of_range.status_code == 400
    assert client.get("/api/v1/instruments/search", {"q": "missing"}).data["results"] == []


def test_register_reuses_verified_identity_and_refuses_unverified_metadata(mapped):
    client = APIClient()
    data = {"provider": "ALPACA", "provider_symbol": "aapl", "exchange": "xnas", "type": "STOCK"}
    url = "/api/v1/instruments"
    for _ in range(2):
        response = client.post(url, data, format="json")
        assert response.status_code == 200
        assert response.data["id"] == str(mapped.id)
        assert response.data["provider_mapping"]["provider_symbol"] == "AAPL"

    assert_response_matches_schema(client, url, response, "post")

    for changes in ({"exchange": "XNYS"}, {"type": "ETF"}, {"provider_symbol": "ZZZ"}):
        response = client.post(url, {**data, **changes}, format="json")
        assert response.status_code == 400
        assert response.data["type"] == "urn:traiding:error:unsupported-capability"
    assert Instrument.objects.count() == ProviderMapping.objects.count() == 1
