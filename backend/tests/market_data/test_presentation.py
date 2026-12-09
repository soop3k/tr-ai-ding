from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from jobs.models import Job
from market_data.models import Candle, ImportRun, Instrument


pytestmark = pytest.mark.django_db


def _instrument() -> Instrument:
    return Instrument.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
        name="Apple Inc.",
    )


def test_candle_read_returns_provenance_and_lossless_decimal_values() -> None:
    instrument = _instrument()
    Candle.objects.create(
        instrument=instrument,
        interval="1D",
        open_time=datetime(2026, 1, 2, tzinfo=timezone.utc),
        close_time=datetime(2026, 1, 3, tzinfo=timezone.utc),
        open=Decimal("100.10"),
        high=Decimal("101.20"),
        low=Decimal("99.90"),
        close=Decimal("100.75"),
        volume=Decimal("1234"),
        currency="USD",
        provider="ALPACA",
        provider_symbol="AAPL",
        feed="iex",
        adjustment="raw",
        fetched_at=datetime(2026, 1, 3, tzinfo=timezone.utc),
        quality_flags=["DELAYED"],
    )

    response = APIClient().get(
        f"/api/v1/instruments/{instrument.id}/candles",
        {
            "interval": "1D",
            "limit": 10,
            "from": "2026-01-02T00:00:00Z",
            "to": "2026-01-03T00:00:00Z",
        },
    )

    assert response.status_code == 200
    assert response.data["candles"][0]["close"] == "100.7500000000"
    assert response.data["candles"][0]["feed"] == "iex"
    assert response.data["candles"][0]["quality_flags"] == ["DELAYED"]


def test_candle_read_rejects_unbounded_range_and_import_not_found_is_problem_details() -> None:
    instrument = _instrument()
    response = APIClient().get(
        f"/api/v1/instruments/{instrument.id}/candles?interval=1D&from=2020-01-01T00:00:00Z&to=2022-01-01T00:00:00Z"
    )
    assert response.status_code == 400
    assert response.data["type"] == "urn:traiding:error:validation-error"

    missing = APIClient().get(f"/api/v1/imports/{uuid4()}")
    assert missing.status_code == 404
    assert missing.data["type"] == "urn:traiding:error:import-not-found"


def test_import_status_exposes_counts_and_selected_route() -> None:
    instrument = _instrument()
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="a" * 64,
    )
    run = ImportRun.objects.create(
        job=job,
        instrument=instrument,
        interval="1D",
        provider="ALPACA",
        selected_route={"provider": "ALPACA", "feed": "iex"},
        inserted_count=3,
    )

    response = APIClient().get(f"/api/v1/imports/{run.id}")

    assert response.status_code == 200
    assert response.data["inserted_count"] == 3
    assert response.data["selected_route"]["feed"] == "iex"


def test_import_create_is_async_and_idempotent() -> None:
    instrument = _instrument()
    client = APIClient()
    key = str(uuid4())
    payload = {
        "instrument_id": str(instrument.id),
        "interval": "1D",
        "feed": "iex",
        "adjustment": "raw",
    }

    response = client.post("/api/v1/imports", payload, format="json", HTTP_IDEMPOTENCY_KEY=key)
    replay = client.post("/api/v1/imports", payload, format="json", HTTP_IDEMPOTENCY_KEY=key)

    assert response.status_code == 202
    assert replay.status_code == 202
    assert response.data["job_id"] == replay.data["job_id"]
    assert Job.objects.filter(job_type="MARKET_IMPORT").count() == 1
    assert not Job.objects.get(pk=response.data["job_id"]).result
