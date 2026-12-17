from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from django.test.utils import CaptureQueriesContext
from django.db import connection
from rest_framework.test import APIClient

from jobs.models import Job
from market_data.models import Candle, Instrument, WatchlistEntry
from technical_analysis.models import AnalysisRun, AnalysisSnapshot

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


@pytest.fixture
def instrument():
    return Instrument.objects.create(
        ticker="AAPL",
        name="Apple Inc.",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
    )


def test_local_catalog_is_bounded_and_side_effect_free(instrument):
    client = APIClient()
    response = client.get("/api/v1/instruments", {"q": "AAPL", "limit": 10})
    assert response.status_code == 200
    assert response.data["results"][0]["id"] == str(instrument.pk)
    assert response.data["has_more"] is False


def test_watchlist_duplicate_is_idempotent_and_delete_preserves_instrument(instrument):
    client = APIClient()
    url = "/api/v1/watchlist"
    first = client.post(url, {"instrument_id": str(instrument.pk)}, format="json")
    second = client.post(url, {"instrument_id": str(instrument.pk)}, format="json")
    assert first.status_code == 201
    assert second.status_code == 200
    assert WatchlistEntry.objects.count() == 1
    entry_id = first.data["id"]
    assert client.delete(f"{url}/{entry_id}").status_code == 204
    assert Instrument.objects.filter(pk=instrument.pk).exists()


def test_watchlist_exposes_persisted_price_and_explicit_missing_indicators(instrument):
    now = datetime.now(timezone.utc)
    Candle.objects.create(
        instrument=instrument,
        interval="1D",
        open_time=now - timedelta(days=1),
        close_time=now,
        open=Decimal("99"),
        high=Decimal("101"),
        low=Decimal("98"),
        close=Decimal("100"),
        volume=Decimal("10"),
        currency="USD",
        provider="ALPACA",
        provider_symbol="AAPL",
        fetched_at=now,
    )
    client = APIClient()
    created = client.post("/api/v1/watchlist", {"instrument_id": str(instrument.pk)}, format="json")
    assert created.status_code == 201
    response = client.get("/api/v1/watchlist")
    assert response.status_code == 200
    row = response.data["results"][0]
    assert row["price"] == "100.0000000000"
    assert row["rsi"] is None
    assert row["rvol"] is None


def test_watchlist_read_is_bounded_for_multiple_entries(instrument):
    second = Instrument.objects.create(
        ticker="MSFT", name="Microsoft", exchange="XNAS", currency="USD", instrument_type="STOCK"
    )
    client = APIClient()
    for item in (instrument, second):
        assert (
            client.post(
                "/api/v1/watchlist", {"instrument_id": str(item.pk)}, format="json"
            ).status_code
            == 201
        )
    with CaptureQueriesContext(connection) as queries:
        response = client.get("/api/v1/watchlist", {"limit": 100})
    assert response.status_code == 200
    assert len(response.data["results"]) == 2
    assert len(queries) <= 8


def test_settings_are_persistent_and_reject_unknown_fields():
    client = APIClient()
    initial = client.get("/api/v1/settings")
    assert initial.status_code == 200
    update = client.patch(
        "/api/v1/settings",
        {"version": initial.data["version"], "values": {"preset": "SWING", "main_interval": "1h"}},
        format="json",
    )
    assert update.status_code == 200
    assert client.get("/api/v1/settings").data["values"]["preset"] == "SWING"
    assert (
        client.patch(
            "/api/v1/settings", {"values": {"api_key": "secret"}}, format="json"
        ).status_code
        == 400
    )


def test_configuration_exposes_intraday_and_swing_presets():
    response = APIClient().get("/api/v1/analysis/configuration")
    assert response.status_code == 200
    assert response.data["presets"]["INTRADAY"]["main_interval"] == "5m"
    assert response.data["presets"]["SWING"]["confirmation_interval"] == "1D"


def test_dashboard_empty_state_is_database_only():
    response = APIClient().get("/api/v1/dashboard")
    assert response.status_code == 200
    assert response.data["observed"] == 0
    assert response.data["analyses_today"] == 0
    assert response.data["active_jobs"] == []


def test_dashboard_aggregates_persisted_watchlist_analysis_and_job(instrument):
    client = APIClient()
    assert (
        client.post(
            "/api/v1/watchlist", {"instrument_id": str(instrument.pk)}, format="json"
        ).status_code
        == 201
    )
    snapshot = AnalysisSnapshot.objects.create(
        instrument=instrument,
        interval="1D",
        instrument_timezone="UTC",
        requested_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
        requested_to=datetime(2026, 1, 2, tzinfo=timezone.utc),
        candles=[],
        selected_indicators={},
        algorithm_versions={},
        config_version="1",
        content_hash="a" * 64,
    )
    AnalysisRun.objects.create(instrument=instrument, input_snapshot=snapshot, status="COMPLETED")
    Job.objects.create(
        job_type="TECHNICAL_ANALYSIS",
        status="RUNNING",
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="b" * 64,
    )
    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    assert response.data["observed"] == 1
    assert response.data["analyses_today"] == 1
    assert response.data["active_jobs"][0]["type"] == "TECHNICAL_ANALYSIS"
    assert response.data["recent_analyses"][0]["ticker"] == "AAPL"


def test_technical_preview_is_read_only(instrument):
    now = datetime.now(timezone.utc)
    for index in range(20):
        value = Decimal(100 + index)
        Candle.objects.create(
            instrument=instrument,
            interval="1D",
            open_time=now - timedelta(days=3 - index),
            close_time=now - timedelta(days=2 - index),
            open=value,
            high=value + 1,
            low=value - 1,
            close=value,
            volume=Decimal("10"),
            currency="USD",
            provider="ALPACA",
            provider_symbol="AAPL",
            fetched_at=now,
        )
    response = APIClient().get(
        "/api/v1/analysis/technical-preview",
        {"instrument_id": str(instrument.pk), "interval": "1D", "indicator": "sma", "limit": 20},
    )
    assert response.status_code == 200
    assert response.data["status"] == "available"
    assert response.data["values"]
    assert Job.objects.count() == 0
    assert AnalysisRun.objects.count() == 0


def test_analysis_history_supports_bounded_filters_without_recalculating(instrument):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    snapshots = []
    for index in range(2):
        snapshots.append(
            AnalysisSnapshot.objects.create(
                instrument=instrument,
                interval="1D",
                instrument_timezone="UTC",
                requested_from=base,
                requested_to=base + timedelta(days=1),
                candles=[],
                selected_indicators={},
                algorithm_versions={},
                config_version="1",
                content_hash=f"{index + 1:x}" * 64,
            )
        )
    first = AnalysisRun.objects.create(
        instrument=instrument, input_snapshot=snapshots[0], status="COMPLETED"
    )
    second = AnalysisRun.objects.create(
        instrument=instrument, input_snapshot=snapshots[1], status="FAILED"
    )
    AnalysisRun.objects.filter(pk=first.pk).update(created_at=base + timedelta(hours=1))
    AnalysisRun.objects.filter(pk=second.pk).update(created_at=base + timedelta(hours=2))

    client = APIClient()
    response = client.get(
        "/api/v1/analysis/runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "status": "COMPLETED",
            "from": base.isoformat(),
            "to": (base + timedelta(days=1)).isoformat(),
            "limit": 1,
        },
    )
    assert response.status_code == 200
    assert response.data["results"][0]["id"] == str(first.pk)
    assert response.data["has_more"] is False
    assert client.get("/api/v1/analysis/runs", {"unexpected": "value"}).status_code == 400
    assert client.get("/api/v1/analysis/runs", {"from": "2026-01-01"}).status_code == 400
