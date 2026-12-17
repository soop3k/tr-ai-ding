from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
import yaml
from django.utils import timezone
from rest_framework.test import APIClient

from jobs.models import Job, Outbox
from market_data.models import Instrument
from technical_analysis.application import (
    MAX_INPUT_CANDLES,
    _bounded_result_values,
    _ensure_compatible_series,
)

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


def test_configuration_publishes_bounded_versioned_indicators():
    response = APIClient().get("/api/v1/analysis/configuration")
    assert response.status_code == 200
    assert response.data["max_input_candles"] == MAX_INPUT_CANDLES == 5000
    assert response.data["indicators"]["sma"]["defaults"] == {"period": 20}
    assert response.data["indicators"]["sma"]["parameters"]["period"] == {
        "minimum": 2,
        "maximum": 500,
    }
    for base in ("sma", "ema"):
        assert response.data["indicators"][base]["defaults"] == {"period": 20}
        preset = response.data["indicators"][f"{base}_50"]
        assert preset["defaults"] == {"period": 50}
        assert preset["parameters"] == response.data["indicators"][base]["parameters"]
        assert preset["algorithm_version"] == response.data["indicators"][base]["algorithm_version"]


def test_technical_run_validates_and_enqueues_using_existing_job_registry():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "history_days": 20,
            "indicators": {"sma": {"period": 3}},
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    assert response["Location"] == response.data["status_url"]
    job = Job.objects.get(pk=response.data["job_id"])
    assert job.job_type == "TECHNICAL_ANALYSIS"
    assert (
        Outbox.objects.get(message_id=job.active_message_id).payload["message_type"]
        == "RunTechnicalAnalysis"
    )


def test_technical_run_selects_both_moving_average_periods_when_indicators_are_omitted():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {"instrument_id": str(instrument.pk), "interval": "1D"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    selected = Job.objects.get(pk=response.data["job_id"]).payload["indicators"]
    assert {key: selected[key] for key in ("sma", "sma_50", "ema", "ema_50")} == {
        "sma": {"period": 20},
        "sma_50": {"period": 50},
        "ema": {"period": 20},
        "ema_50": {"period": 50},
    }


def test_technical_run_accepts_and_freezes_paired_configuration():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    configuration = {
        "main_interval": "5m",
        "main_history_days": 30,
        "confirmation_interval": "1h",
        "confirmation_history_days": 60,
        "layers": {"main": ["ema20", "volume"], "confirmation": ["ema50"]},
    }
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {"instrument_id": str(instrument.pk), "interval": "5m", "configuration": configuration},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    assert Job.objects.get(pk=response.data["job_id"]).payload["configuration"] == configuration


def test_unsupported_indicator_and_bad_period_have_no_side_effects():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    for indicators in ({"buy_signal": {}}, {"sma": {"period": 501}}):
        response = APIClient().post(
            "/api/v1/analysis/technical-runs",
            {
                "instrument_id": str(instrument.pk),
                "interval": "1D",
                "indicators": indicators,
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        assert response.status_code == 400
        assert response["Content-Type"].startswith("application/problem+json")
    assert not Job.objects.exists()
    assert not Outbox.objects.exists()


@pytest.mark.parametrize(
    "changes",
    [
        {"unknown": "ignored"},
        {"history_days": "20"},
        {"indicators": {"sma": {"period": "3"}}},
    ],
)
def test_technical_run_rejects_fields_outside_the_json_contract(changes):
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {"instrument_id": str(instrument.pk), "interval": "1D", **changes},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 400
    assert response["Content-Type"].startswith("application/problem+json")
    assert not Job.objects.exists()
    assert not Outbox.objects.exists()


def test_idempotency_key_replay_and_conflict():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    client = APIClient()
    key = str(uuid4())
    body = {
        "instrument_id": str(instrument.pk),
        "interval": "1D",
        "indicators": {"sma": {"period": 3}},
    }
    first = client.post(
        "/api/v1/analysis/technical-runs", body, format="json", HTTP_IDEMPOTENCY_KEY=key
    )
    replay = client.post(
        "/api/v1/analysis/technical-runs", body, format="json", HTTP_IDEMPOTENCY_KEY=key
    )
    conflict = client.post(
        "/api/v1/analysis/technical-runs",
        {**body, "indicators": {"sma": {"period": 4}}},
        format="json",
        HTTP_IDEMPOTENCY_KEY=key,
    )
    assert first.data["job_id"] == replay.data["job_id"]
    assert conflict.status_code == 409
    assert Job.objects.count() == 1


def test_history_intent_is_stable_and_distinct_keys_share_active_job():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    client = APIClient()
    body = {
        "instrument_id": str(instrument.pk),
        "interval": "1D",
        "history_days": 20,
        "indicators": {"sma": {"period": 3}},
    }
    first = client.post(
        "/api/v1/analysis/technical-runs", body, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
    )
    second = client.post(
        "/api/v1/analysis/technical-runs", body, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
    )
    changed = client.post(
        "/api/v1/analysis/technical-runs",
        {**body, "indicators": {"sma": {"period": 4}}},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert first.status_code == second.status_code == changed.status_code == 202
    assert first.data["job_id"] == second.data["job_id"]
    assert changed.data["job_id"] != first.data["job_id"]
    assert Job.objects.count() == 2
    assert Outbox.objects.count() == 2


def test_technical_run_rejects_future_range():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    start = timezone.now() + timedelta(days=2)
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "from_date": start.isoformat(),
            "to_date": (start + timedelta(days=1)).isoformat(),
            "indicators": {"sma": {"period": 3}},
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 400
    assert not Job.objects.exists()


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2025-01-01T00:00:00", "2025-01-02T00:00:00Z"),
        ("2025-01-01T00:00:00Z", "2025-01-02T00:00:00"),
    ],
)
def test_technical_run_rejects_offsetless_range(start, end):
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    response = APIClient().post(
        "/api/v1/analysis/technical-runs",
        {
            "instrument_id": str(instrument.pk),
            "interval": "1D",
            "from_date": start,
            "to_date": end,
        },
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 400
    assert response["Content-Type"].startswith("application/problem+json")
    assert not Job.objects.exists()
    assert not Outbox.objects.exists()


def test_incompatible_candle_feeds_are_rejected():
    base = dict(
        provider="ALPACA", feed="iex", adjustment="raw", price_basis="PROVIDER", currency="USD"
    )
    with pytest.raises(ValueError, match="incompatible-candle-series"):
        _ensure_compatible_series(
            [SimpleNamespace(**base), SimpleNamespace(**{**base, "feed": "sip"})]
        )


def test_run_result_series_is_capped_with_truncation_marker():
    values, truncated = _bounded_result_values([{"value": index} for index in range(5001)])
    assert len(values) == 5000
    assert truncated


def test_shared_openapi_job_contract_includes_technical_results():
    schema_path = Path(__file__).resolve().parents[2] / "docs" / "openapi.yaml"
    schema = yaml.safe_load(schema_path.read_text())["components"]["schemas"]
    assert "TECHNICAL_ANALYSIS" in schema["Job"]["properties"]["job_type"]["enum"]
    assert "#/components/schemas/TechnicalAnalysisJobResult" in str(
        schema["Job"]["properties"]["result"]["oneOf"]
    )
    technical_result = schema["TechnicalAnalysisJobResult"]
    assert set(technical_result["required"]) == {
        "outcome",
        "analysis_run_id",
        "snapshot_id",
        "result_url",
        "snapshot_url",
    }
    assert "INSUFFICIENT_DATA" in technical_result["properties"]["outcome"]["enum"]


def test_shared_openapi_documents_technical_input_limit_and_terminal_job_failure():
    schema_path = Path(__file__).resolve().parents[2] / "docs" / "openapi.yaml"
    document = yaml.safe_load(schema_path.read_text())
    configuration = document["components"]["schemas"]["AnalysisConfiguration"]
    assert "max_input_candles" in configuration["required"]
    limit = configuration["properties"]["max_input_candles"]
    assert limit["type"] == "integer"
    assert limit["minimum"] == 1
    assert limit["example"] == MAX_INPUT_CANDLES

    accepted = document["paths"]["/api/v1/analysis/technical-runs"]["post"]["responses"]["202"]
    assert "TECHNICAL_INPUT_LIMIT_EXCEEDED" in accepted["description"]
    assert "FAILED" in accepted["description"]
