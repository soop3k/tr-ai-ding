"""Start the disposable E2E backend with verified mappings and bounded local provider fixtures."""

import os
from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

import django
import httpx
from django.conf import settings
from django.core.management import call_command
from django.db import transaction
from django.test import override_settings
from django.utils import timezone

_COUNTS = {"E2ESMA": 4, "E2ESCARCE": 2, "E2EREPORT": 80}


def _market_read_response(request: httpx.Request) -> httpx.Response:
    """Replace only the vendor transport; browser, DRF and persistence remain real."""
    if request.method != "GET" or request.url.host != "api.twelvedata.com":
        return httpx.Response(404)
    symbol = request.url.params.get("symbol", "").upper()
    identity = {"symbol": "E2EQUOTE", "mic_code": "XNAS", "currency": "USD"}
    if request.url.path == "/symbol_search" and symbol in {"E2EQUOTE", "BROWSER QUOTE"}:
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": [
                    {
                        **identity,
                        "instrument_type": "Common Stock",
                        "instrument_name": "Browser Quote",
                        "exchange_timezone": "America/New_York",
                    },
                    {
                        **identity,
                        "mic_code": "XNYS",
                        "instrument_type": "ETF",
                        "instrument_name": "Browser Quote ETF",
                        "exchange_timezone": "America/New_York",
                    },
                ],
            },
        )
    if request.url.path == "/symbol_search" and symbol == "AAPL":
        return httpx.Response(
            200,
            json={
                "status": "ok",
                "data": [
                    {
                        "symbol": "AAPL",
                        "mic_code": "XNGS",
                        "currency": "USD",
                        "instrument_type": "Common Stock",
                        "instrument_name": "Apple Inc.",
                        "exchange_timezone": "America/New_York",
                    },
                ],
            },
        )
    if symbol != "E2EQUOTE" or request.url.params.get("mic_code") != "XNAS":
        return httpx.Response(404)
    if request.url.path == "/quote":
        return httpx.Response(
            200,
            json={
                **identity,
                "last_quote_at": int(timezone.now().timestamp()),
                "close": "199.125",
            },
        )
    if request.url.path == "/statistics":
        return httpx.Response(
            200,
            json={
                "meta": identity,
                "statistics": {"valuations_metrics": {"market_capitalization": "3000000000"}},
            },
        )
    if request.url.path == "/profile":
        return httpx.Response(200, json={**identity, "sector": "Technology"})
    return httpx.Response(404)


def _seed() -> None:
    from jobs.models import Job
    from market_data.models import Candle, ImportRun, Instrument, ProviderMapping, SourceStatus

    now = timezone.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    with transaction.atomic():
        SourceStatus.objects.create(
            provider="TWELVE_DATA",
            market="US",
            feed="twelve_data",
            status=SourceStatus.Status.UP,
            checked_at=now,
            capabilities={
                "provider_symbol": "AAPL",
                "provider_venue": "XNGS",
                "currency": "USD",
                "timezone": "America/New_York",
                "instrument_type": "STOCK",
                "coverage_start": (today - timedelta(days=14)).isoformat(),
                "coverage_end": (today - timedelta(days=1)).isoformat(),
                "observed_daily_opens": [(today - timedelta(days=14)).isoformat()],
            },
        )
        counts = {**_COUNTS, "E2EFULL": 4} if os.environ.get("E2E_AI_FIXTURE") == "1" else _COUNTS
        for symbol, count in counts.items():
            instrument = Instrument.objects.create(
                ticker=symbol,
                exchange="XNAS",
                currency="USD",
                instrument_type=Instrument.InstrumentType.US_EQUITY,
                name=f"Test instrument {symbol}",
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
                close = Decimal(10 + index)
                if symbol == "E2EREPORT":
                    swing = 6 - abs((index + 4) % 12 - 6)
                    close = Decimal(9350 + index * 36 + swing * 150) / 100
                Candle.objects.create(
                    instrument=instrument,
                    interval="1D",
                    open_time=opened,
                    close_time=opened + timedelta(days=1),
                    open=close - 1 if symbol == "E2EREPORT" else 10,
                    high=close + 2,
                    low=close - 2 if symbol == "E2EREPORT" else 9,
                    close=close,
                    volume=2200000 + (index % 11) * 145000 if symbol == "E2EREPORT" else 100 + index,
                    currency="USD",
                    provider="ALPACA",
                    provider_symbol=symbol,
                    feed="iex",
                    adjustment="raw",
                    fetched_at=now,
                    delayed=symbol == "E2EREPORT",
                    is_closed=True,
                )

        instrument = Instrument.objects.get(ticker="E2ESMA")
        # A previous terminal import remains reachable after a fresh browser
        # session. Page two must be a real database page, not a browser fixture.
        for _ in range(21):
            job = Job.objects.create(
                job_type="MARKET_IMPORT",
                status=Job.Status.COMPLETED,
                progress=100,
                finished_at=now,
                active_message_id=uuid4(),
                request_idempotency_key=uuid4(),
                request_hash=uuid4().hex,
            )
            ImportRun.objects.create(
                job=job,
                instrument=instrument,
                status=ImportRun.Status.COMPLETED,
                interval="1D",
                provider="ALPACA",
                provider_symbol="E2ESMA",
                feed="iex",
                adjustment="raw",
                inserted_count=4,
                selected_route={"delayed": False, "stale": False, "fetched_at": now.isoformat()},
            )

        blocked_job = Job.objects.create(
            job_type="MARKET_IMPORT",
            status=Job.Status.FAILED,
            error_code="DATA_INCOMPATIBLE",
            error_message="No compatible provider route.",
            finished_at=now,
            active_message_id=uuid4(),
            request_idempotency_key=uuid4(),
            request_hash=uuid4().hex,
        )
        ImportRun.objects.create(
            job=blocked_job,
            instrument=instrument,
            status=ImportRun.Status.FAILED,
            interval="1D",
            provider="ALPACA",
            provider_symbol=instrument.ticker,
            feed="iex",
            adjustment="raw",
            fallback_decisions=[{"provider": "ALPACA", "error_code": "PROVIDER_UNAVAILABLE"}],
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

    from market_data import instrument_views, quote_service
    from market_data.providers.twelve_data import TwelveDataReadAdapter

    _seed()
    catalog = TwelveDataReadAdapter(
        api_key="fixture-key", transport=httpx.MockTransport(_market_read_response)
    )
    # No production HTTP for browser discovery or reads. Worker processes are
    # not patched and keep the disposable runner's empty provider credentials.
    with (
        override_settings(MARKET_DATA_PROVIDER_CONFIGURED={"ALPACA": True, "TWELVE_DATA": True}),
        patch.object(instrument_views, "_twelve_catalog", return_value=catalog),
        patch.object(quote_service, "TwelveDataReadAdapter", return_value=catalog),
    ):
        call_command("runserver", "0.0.0.0:8000", use_reloader=False)


if __name__ == "__main__":
    main()
