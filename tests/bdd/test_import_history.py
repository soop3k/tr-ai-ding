from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from pytest_bdd import given, scenarios, then, when
from rest_framework.test import APIClient

from jobs.models import Job
from jobs.worker import JobWorker
from market_data.import_flow import FetchedMarketImport
from market_data.models import Instrument, ProviderMapping
from market_data.provider_port import Adjustment, Candle, Feed, ProviderProvenance, ProviderResult

pytestmark = [pytest.mark.django_db, pytest.mark.bdd]

scenarios("../features/import-history.feature")


@dataclass(frozen=True)
class CompletedImport:
    job_id: str
    instrument_id: str


@given(
    "a completed import and a pending import for the same instrument",
    target_fixture="completed_import",
)
def recorded_imports() -> CompletedImport:
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", instrument_type="STOCK", currency="USD"
    )
    ProviderMapping.objects.create(
        instrument=instrument,
        provider="ALPACA",
        provider_symbol="AAPL",
        venue="XNAS",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    client = APIClient()

    def submit(start: str, end: str) -> str:
        response = client.post(
            "/api/v1/imports",
            {
                "instrument_id": str(instrument.pk),
                "interval": "1D",
                "from_date": start,
                "to_date": end,
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        assert response.status_code == 202, response.data
        assert response.data["status"] == "PENDING"
        return response.data["job_id"]

    job_id = submit("2025-01-02T00:00:00Z", "2025-01-03T00:00:00Z")
    worker = JobWorker(worker_id="import-history-bdd")
    claimed = worker.claim(Job.objects.get(pk=job_id).active_message_id)
    assert claimed is not None and claimed is not False
    closed = datetime(2025, 1, 2, 21, tzinfo=timezone.utc)
    # Give the real finalizer a normalized provider observation without calling a vendor.
    fetched = FetchedMarketImport(
        result=ProviderResult(
            candles=(
                Candle(
                    open_time=datetime(2025, 1, 2, 14, 30, tzinfo=timezone.utc),
                    close_time=closed,
                    open=Decimal("100"),
                    high=Decimal("102"),
                    low=Decimal("98"),
                    close=Decimal("101"),
                    volume=Decimal("300"),
                ),
            ),
            provenance=ProviderProvenance(
                provider="ALPACA",
                provider_symbol="AAPL",
                feed=Feed.IEX,
                adjustment=Adjustment.RAW,
                fetched_at=closed,
            ),
        ),
        route={"provider": "ALPACA", "provider_symbol": "AAPL", "feed": "iex", "adjustment": "raw"},
    )
    assert worker.finalize_success(claimed, {}, fetched=fetched)
    submit("2025-01-03T00:00:00Z", "2025-01-04T00:00:00Z")
    return CompletedImport(job_id, str(instrument.pk))


@when(
    "a new client filters the job history for completed imports of that instrument",
    target_fixture="history",
)
def filter_history(completed_import: CompletedImport):
    client = APIClient()
    response = client.get(
        "/api/v1/system/jobs",
        {"type": "MARKET_IMPORT", "status": "COMPLETED", "instrument": completed_import.instrument_id},
    )
    assert response.status_code == 200, response.data
    return client, response.data


@then("only the completed import is listed and its links reopen the job and its candle result")
def reopen_import(completed_import: CompletedImport, history) -> None:
    client, page = history
    assert page["count"] == 1
    (row,) = page["results"]
    assert row["id"] == completed_import.job_id
    assert row["instrument"]["id"] == completed_import.instrument_id

    job = client.get(row["status_url"])
    result = client.get(row["result_url"])
    assert job.status_code == result.status_code == 200
    assert job.data["id"] == result.data["job_id"] == completed_import.job_id
    assert job.data["status"] == result.data["status"] == "COMPLETED"
    assert job.data["result"]["import_id"] == result.data["id"]
    assert result.data["inserted_count"] == 1
