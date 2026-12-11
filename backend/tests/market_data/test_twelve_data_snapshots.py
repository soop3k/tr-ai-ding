from datetime import datetime, timezone
from decimal import Decimal

import httpx
import pytest

from market_data.provider_port import ProviderError, ProviderErrorCode
from market_data.providers.twelve_data import TwelveDataReadAdapter

pytestmark = pytest.mark.unit
KEY = "test-credential"


def adapter(handler):
    return TwelveDataReadAdapter(api_key=KEY, transport=httpx.MockTransport(handler))


def test_quote_uses_observation_time_and_explicit_mic():
    def serve(request):
        assert request.url.path == "/quote"
        assert request.url.params["mic_code"] == "XNAS"
        assert KEY not in str(request.url)
        return httpx.Response(
            200,
            json={
                "symbol": "AAPL",
                "mic_code": "XNAS",
                "currency": "USD",
                "close": "153.95",
                "timestamp": 1733241600,
                "last_quote_at": 1733245200,
            },
        )

    result = adapter(serve).quote(symbol="AAPL", venue="XNAS")
    assert result.price == Decimal("153.95")
    assert result.exchange == "XNAS"
    assert result.as_of == datetime.fromtimestamp(1733245200, timezone.utc)


def test_statistics_and_profile_keep_missing_fields_and_unknown_source_timestamp():
    def serve(request):
        if request.url.path == "/statistics":
            return httpx.Response(
                200,
                json={
                    "meta": {"symbol": "AAPL", "mic_code": "XNAS", "currency": "USD"},
                    "statistics": {"valuations_metrics": {"market_capitalization": 2500000000000}},
                },
            )
        assert request.url.path == "/profile"
        return httpx.Response(
            200,
            json={
                "symbol": "AAPL",
                "mic_code": "XNAS",
                "sector": "Technology",
            },
        )

    result = adapter(serve).fundamentals(symbol="AAPL", venue="XNAS")
    assert result.as_of is None
    assert result.values == {
        "market_capitalization": Decimal("2500000000000"),
        "sector": "Technology",
        "industry": None,
    }


@pytest.mark.parametrize(
    ("status", "code"),
    [
        (401, ProviderErrorCode.AUTHENTICATION_FAILED),
        (403, ProviderErrorCode.UNSUPPORTED_CAPABILITY),
        (429, ProviderErrorCode.RATE_LIMITED),
        (200, ProviderErrorCode.INVALID_PROVIDER_RESPONSE),
    ],
)
def test_upstream_errors_are_normalized_without_upstream_body(status, code):
    def serve(request):
        return httpx.Response(status, content=KEY)

    with pytest.raises(ProviderError) as found:
        adapter(serve).quote(symbol="AAPL")
    assert found.value.code is code
    assert KEY not in str(found.value)


def test_timeout_is_sanitized():
    def serve(request):
        raise httpx.ReadTimeout(KEY, request=request)

    with pytest.raises(ProviderError) as found:
        adapter(serve).quote(symbol="AAPL")
    assert found.value.code is ProviderErrorCode.PROVIDER_UNAVAILABLE
    assert KEY not in str(found.value)


def test_profile_remains_available_when_statistics_is_not_entitled():
    def serve(request):
        if request.url.path == "/statistics":
            return httpx.Response(403)
        assert request.url.path == "/profile"
        return httpx.Response(
            200,
            json={
                "symbol": "AAPL",
                "mic_code": "XNAS",
                "sector": "Technology",
            },
        )

    result = adapter(serve).fundamentals(symbol="AAPL", venue="XNAS", currency="USD")
    assert result.values["sector"] == "Technology"
    assert result.values["market_capitalization"] is None
    assert result.unsupported_fields == ("market_capitalization",)
    assert result.field_provenance["sector"] == ("PROFILE", None)


def test_twelve_rate_limit_keeps_safe_retry_after_header():
    def serve(request):
        return httpx.Response(429, headers={"Retry-After": "17"}, content=KEY)

    with pytest.raises(ProviderError) as found:
        adapter(serve).quote(symbol="AAPL")

    assert found.value.retry_after_seconds == 17
    assert KEY not in str(found.value)
