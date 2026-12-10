from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from jobs.models import Job
from market_data.models import ImportRun, Instrument

pytestmark = [pytest.mark.django_db, pytest.mark.contract]
PATH = "/api/v1/system/jobs"


def make_job(at: datetime, **fields: str) -> Job:
    job = Job.objects.create(
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        payload={"private": "do-not-export"},
        result={"private": "do-not-export"},
        error_message="do-not-export",
        **fields,
    )
    Job.objects.filter(id=job.id).update(created_at=at)
    return job


def test_history_combines_filters_and_preserves_them_across_pages() -> None:
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    end = start + timedelta(days=4)
    instrument = Instrument.objects.create(
        ticker="MSFT",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
    )
    expected = []
    for day, state in ((0, "COMPLETED"), (1, "FAILED"), (2, "COMPLETED"), (4, "COMPLETED")):
        job = make_job(start + timedelta(days=day), job_type="MARKET_IMPORT", status=state)
        run = ImportRun.objects.create(
            job=job,
            instrument=instrument,
            interval="1D",
            provider="ALPACA",
            status="COMPLETED" if state == "COMPLETED" else "FAILED",
        )
        if state == "COMPLETED" and day < 4:
            expected.insert(0, (job, run))
    make_job(start + timedelta(days=3), status="COMPLETED")
    filters = {
        "status": "COMPLETED",
        "type": "MARKET_IMPORT",
        "instrument": str(instrument.id),
        "from": start.isoformat(),
        "to": end.isoformat(),
        "page_size": "1",
    }
    client = APIClient()
    response = client.get(PATH, filters)

    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert response.data["count"] == 2
    assert response.data["previous"] is None
    job, run = expected[0]
    row = response.data["results"][0]
    assert row["id"] == str(job.id)
    assert row["status_url"] == f"{PATH}/{job.id}"
    assert row["result_url"] == f"/api/v1/imports/{run.id}"
    assert row["instrument"] == {"id": str(instrument.id), "ticker": "MSFT", "exchange": "XNAS"}
    assert "do-not-export" not in response.content.decode()
    query = parse_qs(urlsplit(response.data["next"]).query)
    assert {key: values[0] for key, values in query.items()} == {**filters, "page": "2"}
    next_page = client.get(response.data["next"])
    assert next_page.data["results"][0]["id"] == str(expected[1][0].id)
    assert next_page.data["next"] is None


@pytest.mark.parametrize(
    "query",
    [
        "page=1001",
        "page_size=101",
        "status=WRONG",
        "type=ORDER",
        "instrument=bad",
        "from=2026-03-01",
        "from=2026-03-01T00:00:00Z",
        "from=2026-03-01T00:00:00Z&to=2025-03-01T00:00:00Z",
        "from=2020-03-01T00:00:00Z&to=2026-03-01T00:00:00Z",
        "status=FAILED&status=RUNNING",
    ],
)
def test_bad_history_query_returns_problem_without_querying_jobs(
    query: str,
    django_assert_num_queries,
) -> None:
    with django_assert_num_queries(0):
        response = APIClient().get(f"{PATH}?{query}")

    assert response.status_code == 400
    assert response["Content-Type"].startswith("application/problem+json")
    assert response.data["type"] == "urn:traiding:error:validation-error"
