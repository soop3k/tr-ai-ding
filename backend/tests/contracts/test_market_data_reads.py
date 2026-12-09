from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from jsonschema import Draft4Validator, FormatChecker
from rest_framework.test import APIClient

from jobs.models import Job
from market_data.models import Candle, ImportRun, Instrument


pytestmark = [pytest.mark.django_db, pytest.mark.contract]
START = datetime(2026, 1, 2, tzinfo=timezone.utc)
SECRET = "fixture-secret-never-returned"


@pytest.fixture
def instrument() -> Instrument:
    return Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK"
    )


def assert_response_matches_schema(client, path, response, method="get"):
    schema = client.get("/api/schema/").json()
    media_type = response["Content-Type"].split(";")[0]
    spec = schema["paths"][path][method]["responses"][str(response.status_code)]
    if "$ref" in spec:
        spec = schema["components"]["responses"][spec["$ref"].split("/")[-1]]
    body_schema = spec["content"][media_type]["schema"]

    # Draft 4 validates OpenAPI 3.0's JSON Schema subset; convert nullable types
    # for the response fields exercised by these contract tests.
    def convert(node):
        if isinstance(node, dict):
            result = {key: convert(value) for key, value in node.items()}
            if result.pop("nullable", False) and isinstance(result.get("type"), str):
                result["type"] = [result["type"], "null"]
            return result
        if isinstance(node, list):
            return [convert(value) for value in node]
        return node

    Draft4Validator(
        convert({**body_schema, "components": schema["components"]}),
        format_checker=FormatChecker(),
    ).validate(response.json())


@pytest.mark.parametrize(
    ("job_status", "error_code", "expected_error"),
    [
        ("COMPLETED", None, None),
        ("FAILED", "PROVIDER_UNAVAILABLE", "PROVIDER_UNAVAILABLE"),
        ("FAILED", "UNSUPPORTED_CAPABILITY", "UNSUPPORTED_CAPABILITY"),
        ("FAILED", SECRET, "IMPORT_FAILED"),
        ("RETRYING", "RATE_LIMITED", "RATE_LIMITED"),
        ("INTERRUPTED", "LEASE_EXPIRED", "LEASE_EXPIRED"),
    ],
)
def test_poll_import_status_and_result(instrument, job_status, error_code, expected_error) -> None:
    completed = job_status == "COMPLETED"
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        status=job_status,
        error_code=error_code,
        error_message=SECRET,
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="a" * 64,
        started_at=START,
        finished_at=START + timedelta(seconds=1) if job_status != "RETRYING" else None,
    )
    run = ImportRun.objects.create(
        job=job,
        instrument=instrument,
        status=(
            ImportRun.Status.COMPLETED
            if completed
            else ImportRun.Status.FAILED
            if job_status == "FAILED"
            else ImportRun.Status.PENDING
        ),
        interval="1D",
        provider="ALPACA",
        provider_symbol="AAPL",
        selected_route={
            "provider": "ALPACA",
            "feed": "iex",
            "credentials": SECRET,
            "fetched_at": "2026-01-03T02:00:00+02:00" if completed else SECRET,
        },
        request_observations={"quality_flags": ["DELAYED", SECRET]} if completed else {},
        issues=[SECRET, "DELAYED"] if completed else [SECRET, error_code],
        requested_from=START,
        requested_to=START + timedelta(days=2),
        actual_from=START if completed else None,
        actual_to=START + timedelta(days=1) if completed else None,
        inserted_count=1 if completed else 0,
    )
    client = APIClient()

    response = client.get(f"/api/v1/imports/{run.id}")

    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert SECRET not in response.content.decode()
    assert response.data["id"] == str(run.id)
    assert response.data["job_id"] == str(job.id)
    assert response.data["status"] == job_status
    assert response.data["error_code"] == expected_error
    assert response.data["requested_from"] == "2026-01-02T00:00:00Z"
    assert response.data["actual_from"] == ("2026-01-02T00:00:00Z" if completed else None)
    assert response.data["inserted_count"] == int(completed)
    assert response.data["selected_route"]["provider_symbol"] == "AAPL"
    if completed:
        assert response.data["issues"] == ["DELAYED"]
        assert response.data["quality_flags"] == ["DELAYED"]
        assert response.data["selected_route"]["fetched_at"] == "2026-01-03T00:00:00Z"
    assert_response_matches_schema(client, "/api/v1/imports/{import_id}", response)
    assert client.get(f"/api/v1/system/jobs/{job.id}").data["import_id"] == str(run.id)


def _candle(instrument, time, feed):
    return Candle.objects.create(
        instrument=instrument,
        interval="1D",
        open_time=time,
        close_time=time + timedelta(days=1),
        open=Decimal("100.01"),
        high=Decimal("100.01"),
        low=Decimal("100.01"),
        close=Decimal("100.01"),
        volume=None,
        currency="USD",
        price_basis="raw",
        provider="ALPACA",
        provider_symbol="AAPL",
        feed=feed,
        adjustment="raw",
        delayed=feed == "iex",
        stale=False,
        fetched_at=time + timedelta(days=1),
        quality_flags=["DELAYED", SECRET] if feed == "iex" else [],
    )


def test_candles_page_stably_over_equal_timestamps_and_keep_provenance(instrument) -> None:
    first = _candle(instrument, START, "iex")
    second = _candle(instrument, START, "sip")
    Candle.objects.filter(pk=second.pk).update(low=Decimal(0))
    _candle(instrument, START + timedelta(days=1), "iex")
    path = f"/api/v1/instruments/{instrument.id}/candles"
    params = {
        "interval": "1D",
        "from": "2026-01-01T19:00:00-05:00",
        "to": "2026-01-03T00:00:00Z",
        "limit": 1,
    }
    client = APIClient()

    page = client.get(path, params)
    assert page.status_code == 200
    assert page["Cache-Control"] == "no-store"
    assert SECRET not in page.content.decode()
    assert page.data["candles"] == [
        {
            "id": first.pk,
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "open_time": "2026-01-02T00:00:00Z",
            "close_time": "2026-01-03T00:00:00Z",
            "open": "100.0100000000",
            "high": "100.0100000000",
            "low": "100.0100000000",
            "close": "100.0100000000",
            "volume": None,
            "currency": "USD",
            "price_basis": "raw",
            "provider": "ALPACA",
            "provider_symbol": "AAPL",
            "feed": "iex",
            "adjustment": "raw",
            "delayed": True,
            "stale": False,
            "fetched_at": "2026-01-03T00:00:00Z",
            "is_closed": True,
            "quality_flags": ["DELAYED"],
        }
    ]
    assert page.data["next_cursor"]
    assert_response_matches_schema(client, "/api/v1/instruments/{instrument_id}/candles", page)

    next_page = client.get(path, {**params, "cursor": page.data["next_cursor"]})
    assert next_page.status_code == 200
    assert [row["id"] for row in next_page.data["candles"]] == [second.pk]
    assert next_page.data["candles"][0]["low"] == "0.0000000000"
    assert next_page.data["next_cursor"] is None

    filtered = client.get(path, {**params, "feed": "sip", "adjustment": "raw"})
    assert filtered.status_code == 200
    assert [row["id"] for row in filtered.data["candles"]] == [second.pk]


@pytest.mark.parametrize(
    ("params", "kind", "status_code"),
    [
        ({"interval": "not-supported"}, "unsupported-capability", 400),
        ({"interval": "1D", "feed": "not-supported"}, "unsupported-capability", 400),
        ({"interval": "1D", "limit": 501}, "validation-error", 400),
        ({"interval": "1D", "cursor": SECRET}, "validation-error", 400),
        ({"interval": "1D", "from": "2026-01-01T00:00:00Z"}, "validation-error", 400),
        (
            {"interval": "1D", "from": "2022-01-01T00:00:00Z", "to": "2024-01-01T00:00:00Z"},
            "validation-error",
            400,
        ),
        (
            {"interval": "1D", "from": "0001-01-01T00:00:00+01:00", "to": "2026-01-01T00:00:00Z"},
            "validation-error",
            400,
        ),
        ({"interval": "1D", "missing": True}, "instrument-not-found", 404),
    ],
)
def test_candle_validation_uses_problem_details(instrument, params, kind, status_code) -> None:
    client = APIClient()
    instrument_id = uuid4() if params.get("missing") else instrument.id
    response = client.get(f"/api/v1/instruments/{instrument_id}/candles", params)

    assert response.status_code == status_code
    assert response["Content-Type"] == "application/problem+json"
    assert response["Cache-Control"] == "no-store"
    assert response.data["type"] == f"urn:traiding:error:{kind}"
    assert response.data["trace_id"] == response["X-Trace-ID"]
    assert SECRET not in response.content.decode()
    assert_response_matches_schema(client, "/api/v1/instruments/{instrument_id}/candles", response)


def test_missing_import_has_documented_problem_details() -> None:
    client = APIClient()
    response = client.get(f"/api/v1/imports/{uuid4()}")

    assert response.status_code == 404
    assert response.data["type"] == "urn:traiding:error:import-not-found"
    assert_response_matches_schema(client, "/api/v1/imports/{import_id}", response)


def test_default_candle_window_reads_no_more_than_366_days(instrument, monkeypatch) -> None:
    from market_data import presentation

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return (START + timedelta(days=366)).astimezone(tz)

    monkeypatch.setattr(presentation, "datetime", FixedClock)
    outside = START - timedelta(microseconds=1)
    _candle(instrument, outside, "iex")
    inside = _candle(instrument, START, "iex")
    _candle(instrument, START + timedelta(days=366), "iex")

    response = APIClient().get(f"/api/v1/instruments/{instrument.id}/candles", {"interval": "1D"})

    assert response.status_code == 200
    assert [row["id"] for row in response.data["candles"]] == [inside.pk]


@pytest.mark.django_db(transaction=True)
def test_completed_import_and_candle_are_visible_over_http(instrument, settings, request) -> None:
    import json
    from urllib.request import urlopen

    # Django’s live test server wraps WSGI with a static handler that needs a URL.
    settings.STATIC_URL = "/static/"
    live_server = request.getfixturevalue("live_server")
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        status=Job.Status.COMPLETED,
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="a" * 64,
        finished_at=START + timedelta(days=1),
    )
    run = ImportRun.objects.create(
        job=job,
        instrument=instrument,
        status=ImportRun.Status.COMPLETED,
        interval="1D",
        provider="ALPACA",
        provider_symbol="AAPL",
        selected_route={"delayed": True, "stale": False},
        actual_from=START,
        actual_to=START + timedelta(days=1),
        inserted_count=1,
    )
    candle = _candle(instrument, START, "iex")

    with urlopen(f"{live_server.url}/api/v1/imports/{run.id}", timeout=5) as response:
        payload = json.load(response)
    assert payload["status"] == "COMPLETED"
    assert payload["selected_route"]["delayed"] is True
    assert payload["inserted_count"] == 1

    with urlopen(
        f"{live_server.url}/api/v1/instruments/{instrument.id}/candles"
        "?interval=1D&from=2026-01-02T00:00:00Z&to=2026-01-03T00:00:00Z",
        timeout=5,
    ) as response:
        payload = json.load(response)
    assert [row["id"] for row in payload["candles"]] == [candle.pk]


@pytest.mark.parametrize("legacy", [False, True])
def test_market_import_job_status_schema_accepts_terminal_result(legacy) -> None:
    result = (
        {"status": "SUCCEEDED", "inserted": "1", "updated": "0", "candles": "1"}
        if legacy
        else {
            "import_id": str(uuid4()),
            "inserted": 1,
            "updated": 0,
            "candles": 1,
            "selected_route": {
                "provider": "ALPACA",
                "provider_symbol": "AAPL",
                "feed": "iex",
                "adjustment": "raw",
                "entitlement": None,
                "delayed": True,
                "stale": False,
                "fetched_at": "2026-01-03T00:00:00Z",
            },
            "quality_flags": [],
        }
    )
    job = Job.objects.create(
        job_type="MARKET_IMPORT",
        status=Job.Status.COMPLETED,
        result=result,
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash="a" * 64,
        started_at=START,
        finished_at=START + timedelta(seconds=1),
    )
    client = APIClient()

    response = client.get(f"/api/v1/system/jobs/{job.id}")

    assert response.status_code == 200
    assert response.data["result"]["inserted"] == result["inserted"]
    assert_response_matches_schema(client, "/api/v1/system/jobs/{job_id}", response)
