from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from jobs.models import Job
from market_data.models import ImportRun, Instrument
from technical_analysis.models import AnalysisRun, AnalysisSnapshot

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


def test_active_jobs_include_the_analysis_instrument_and_step_before_snapshot():
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    instrument = Instrument.objects.create(ticker="NVDA", exchange="XNAS", currency="USD")
    running = make_job(
        created + timedelta(minutes=2),
        job_type="TECHNICAL_ANALYSIS",
        status="RUNNING",
        current_step="technical_data_acquisition",
    )
    Job.objects.filter(pk=running.pk).update(
        payload={
            "instrument_id": str(instrument.pk),
            "private": "do-not-export",
        }
    )
    pending = make_job(created, job_type="MARKET_IMPORT", status="PENDING")
    make_job(created + timedelta(minutes=3), job_type="TECHNICAL_ANALYSIS", status="COMPLETED")
    client = APIClient()
    response = client.get(PATH, {"active": "true", "page_size": "1"})

    assert response.status_code == 200
    assert response.data["count"] == 2
    row = response.data["results"][0]
    assert row["id"] == str(running.pk)
    assert row["current_step"] == "technical_data_acquisition"
    assert row["instrument"] == {"id": str(instrument.pk), "ticker": "NVDA", "exchange": "XNAS"}
    assert "do-not-export" not in response.content.decode()
    assert "active=true" in response.data["next"]
    assert client.get(response.data["next"]).data["results"][0]["id"] == str(pending.pk)
    filtered = client.get(PATH, {"active": "true", "instrument": str(instrument.pk)})
    assert [row["id"] for row in filtered.data["results"]] == [str(running.pk)]


@pytest.mark.parametrize(
    "query",
    [
        "page=1001",
        "page_size=101",
        "limit=10",
        "unexpected=value",
        "status=WRONG",
        "active=maybe",
        "type=ORDER",
        "instrument=bad",
        "from=2026-03-01",
        "from=2026-03-01T00:00:00Z",
        "from=2026-03-01T00:00:00Z&to=2025-03-01T00:00:00Z",
        "from=2020-03-01T00:00:00Z&to=2026-03-01T00:00:00Z",
        "status=FAILED&status=RUNNING",
        "page=1&page=2",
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


def test_history_accepts_technical_analysis_type_filter() -> None:
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    expected = make_job(created, job_type="TECHNICAL_ANALYSIS")
    make_job(created + timedelta(seconds=1), job_type="MARKET_IMPORT")

    response = APIClient().get(PATH, {"type": "TECHNICAL_ANALYSIS"})

    assert response.status_code == 200
    assert [row["id"] for row in response.data["results"]] == [str(expected.id)]


def test_history_filters_technical_analysis_jobs_by_instrument() -> None:
    instrument = Instrument.objects.create(
        ticker="MSFT",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
    )
    other_instrument = Instrument.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type="STOCK",
    )

    def attach_analysis_run(job: Job, target: Instrument) -> None:
        snapshot = AnalysisSnapshot.objects.create(
            instrument=target,
            interval="1D",
            instrument_timezone="America/New_York",
            requested_from=datetime(2026, 1, 1, tzinfo=timezone.utc),
            requested_to=datetime(2026, 1, 2, tzinfo=timezone.utc),
            candles=[],
            config_version="test",
            content_hash="0" * 64,
        )
        AnalysisRun.objects.create(instrument=target, input_snapshot=snapshot, job=job)

    expected = make_job(datetime(2026, 1, 1, tzinfo=timezone.utc), job_type="TECHNICAL_ANALYSIS")
    attach_analysis_run(expected, instrument)
    # A Job may match through both reverse relations; pagination must still
    # count it once. The semijoin on AnalysisRun prevents row multiplication.
    ImportRun.objects.create(
        job=expected, instrument=instrument, interval="1D", provider="ALPACA", status="COMPLETED"
    )
    unrelated = make_job(datetime(2026, 1, 2, tzinfo=timezone.utc), job_type="TECHNICAL_ANALYSIS")
    attach_analysis_run(unrelated, other_instrument)
    make_job(datetime(2026, 1, 3, tzinfo=timezone.utc), job_type="MARKET_IMPORT")

    response = APIClient().get(
        PATH,
        {"type": "TECHNICAL_ANALYSIS", "instrument": str(instrument.id), "page_size": "1"},
    )

    assert response.status_code == 200
    assert response.data["count"] == 1
    assert response.data["next"] is None
    assert [row["id"] for row in response.data["results"]] == [str(expected.id)]


def test_history_uses_id_as_stable_newest_first_tiebreaker() -> None:
    created = datetime(2026, 1, 1, tzinfo=timezone.utc)
    older_id = uuid4()
    newer_id = uuid4()
    first = make_job(created, id=older_id)
    second = make_job(created, id=newer_id)
    Job.objects.filter(id__in=(first.id, second.id)).update(created_at=created)

    response = APIClient().get(PATH)

    assert response.status_code == 200
    assert [row["id"] for row in response.data["results"]] == [
        str(max(older_id, newer_id)),
        str(min(older_id, newer_id)),
    ]
