"""Start the isolated E2E backend with seeded candles and a local Assets transport."""

import os
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

import django
import httpx
from django.conf import settings
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

_COUNTS = {"E2ESMA": 4, "E2ESCARCE": 2}


def _asset(symbol: str) -> dict[str, str]:
    return {
        "symbol": symbol,
        "exchange": "NASDAQ",
        "name": f"Test instrument {symbol}",
        "class": "us_equity",
        "status": "active",
    }


def _assets_response(request: httpx.Request) -> httpx.Response:
    if request.method == "GET" and request.url.host == "paper-api.alpaca.markets":
        if request.url.path == "/v2/assets":
            return httpx.Response(200, json=[_asset(symbol) for symbol in _COUNTS])
        for symbol in _COUNTS:
            if request.url.path == f"/v2/assets/{symbol}":
                return httpx.Response(200, json=_asset(symbol))
    return httpx.Response(404)


def _seed() -> None:
    from market_data.models import Candle, Instrument, ProviderMapping

    now = timezone.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with transaction.atomic():
        for symbol, count in _COUNTS.items():
            instrument = Instrument.objects.create(
                ticker=symbol,
                exchange="XNAS",
                currency="USD",
                instrument_type=Instrument.InstrumentType.US_EQUITY,
                name=_asset(symbol)["name"],
                timezone="America/New_York",
            )
            ProviderMapping.objects.create(
                instrument=instrument,
                provider="ALPACA",
                provider_symbol=symbol,
                venue=instrument.exchange,
                verification_status=ProviderMapping.VerificationStatus.VERIFIED,
                verified_at=now,
            )
            for index in range(count):
                opened = today - timedelta(days=count + 2 - index)
                Candle.objects.create(
                    instrument=instrument,
                    interval="1D",
                    open_time=opened,
                    close_time=opened + timedelta(days=1),
                    open=10,
                    high=12 + index,
                    low=9,
                    close=10 + index,
                    volume=100 + index,
                    currency="USD",
                    provider="ALPACA",
                    provider_symbol=symbol,
                    feed="iex",
                    adjustment="raw",
                    fetched_at=now,
                    is_closed=True,
                )


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    database = settings.DATABASES["default"]
    if (
        not os.environ.get("E2E_DISPOSABLE_STACK", "").startswith("traiding-e2e-")
        or database["HOST"] != "postgres"
        or database["NAME"] != "traiding_e2e"
    ):
        raise RuntimeError("The technical fixture is only for the disposable E2E stack")

    from market_data import instrument_views
    from market_data.providers.alpaca_assets import AlpacaAssetsAdapter

    _seed()
    catalog = AlpacaAssetsAdapter("e2e", "e2e", transport=httpx.MockTransport(_assets_response))
    # Only instrument discovery and registration may use this Assets transport.
    # Source settings and market import still see the actual unconfigured provider.
    instrument_settings = SimpleNamespace(MARKET_DATA_PROVIDER_CONFIGURED={"ALPACA": True})
    with (
        patch.object(instrument_views, "settings", instrument_settings),
        patch.object(instrument_views, "_asset_catalog", return_value=catalog),
    ):
        call_command("runserver", "0.0.0.0:8000", use_reloader=False)


if __name__ == "__main__":
    main()
