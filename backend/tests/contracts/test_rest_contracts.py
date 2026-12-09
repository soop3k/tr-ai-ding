from __future__ import annotations

import json
from uuid import uuid4

import pytest
from rest_framework.test import APIClient

from jobs.models import Job


pytestmark = [pytest.mark.django_db, pytest.mark.contract]


def test_create_contract_returns_202_and_location_for_a_pending_job() -> None:
    response = APIClient().post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    assert response.status_code == 202
    assert response["Location"] == response.data["status_url"]
    assert response.data["status"] == Job.Status.PENDING
    assert set(response.data) == {"job_id", "generation", "status", "status_url"}


def test_status_contract_exposes_job_state_without_internal_payload() -> None:
    create = APIClient().post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    response = APIClient().get(create.data["status_url"])

    assert response.status_code == 200
    assert response["Cache-Control"] == "no-store"
    assert {
        "id",
        "job_type",
        "status",
        "generation",
        "attempt_count",
        "progress",
        "current_step",
        "result",
        "error_code",
        "error_message",
        "trace_id",
        "correlation_id",
        "created_at",
        "updated_at",
        "started_at",
        "finished_at",
    } == set(response.data)
    assert "payload" not in response.data


def test_unknown_job_uses_problem_details_contract() -> None:
    response = APIClient().get(f"/api/v1/system/jobs/{uuid4()}")

    assert response.status_code == 404
    assert response["Content-Type"].startswith("application/problem+json")
    assert response["Cache-Control"] == "no-store"
    assert response.data["type"] == "urn:traiding:error:job-not-found"
    assert response.data["title"] == "Job not found"
    assert response.data["status"] == 404
    assert response.data["detail"] == "The requested job does not exist."
    assert len(response.data["trace_id"]) == 32


def test_invalid_create_request_returns_problem_details_and_writes_nothing() -> None:
    response = APIClient().post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": "NOT_A_MODE"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    assert response.status_code == 400
    assert response["Content-Type"].startswith("application/problem+json")
    assert response.data["type"] == "urn:traiding:error:validation-error"
    assert response.data["status"] == 400
    assert response.data["errors"] == [
        {
            "field": "mode",
            "code": "invalid_choice",
            "message": '"NOT_A_MODE" is not a valid choice.',
        }
    ]
    assert Job.objects.count() == 0


def test_retry_of_pending_job_returns_problem_details_with_409() -> None:
    create = APIClient().post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    response = APIClient().post(
        f"/api/v1/system/jobs/{create.data['job_id']}/retry",
        {},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    assert response.status_code == 409
    assert response["Content-Type"].startswith("application/problem+json")
    assert response.data["type"] == "urn:traiding:error:job-not-retryable"
    assert response.data["status"] == 409


def test_links_contract_returns_only_https_allowlisted_tool_urls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_DOMAIN", "app.example.test")
    monkeypatch.setenv("GRAFANA_DOMAIN", "grafana.example.test")
    monkeypatch.setenv("JAEGER_DOMAIN", "https://jaeger.example.test")
    monkeypatch.setenv("KAFKA_UI_DOMAIN", "http://unsafe.example.test")

    response = APIClient().get("/api/v1/system/links")

    assert response.status_code == 200
    assert response.data == {
        "grafana": "https://grafana.example.test",
        "jaeger": "https://jaeger.example.test",
        "kafka_ui": None,
        "swagger": "https://app.example.test/api/docs/",
    }


def test_schema_and_swagger_contracts_are_exposed() -> None:
    client = APIClient()

    schema = client.get("/api/schema/")
    docs = client.get("/api/docs/")

    assert schema.status_code == 200
    assert schema["Content-Type"].startswith("application/json")
    assert schema.data["openapi"] == "3.0.3"
    assert "/api/v1/system/diagnostics/jobs" in schema.data["paths"]
    assert docs.status_code == 200
    assert docs["Content-Type"].startswith("text/html")
    assert "SwaggerUIBundle" in docs.content.decode()
    assert 'request.headers["X-CSRFToken"]' in docs.content.decode()


def test_csrf_failure_is_a_problem_details_response() -> None:
    client = APIClient(enforce_csrf_checks=True)

    response = client.post(
        "/api/v1/system/diagnostics/jobs",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )

    assert response.status_code == 403
    assert response["Content-Type"].startswith("application/problem+json")
    body = json.loads(response.content)
    assert body["type"] == "urn:traiding:error:csrf-failed"
    assert body["status"] == 403
    assert body["trace_id"]


def test_cross_origin_mutation_is_rejected_even_with_a_csrf_token() -> None:
    client = APIClient(enforce_csrf_checks=True)
    csrf = client.get("/api/v1/system/csrf").data["csrf_token"]

    response = client.post(
        "/api/v1/system/diagnostics/jobs",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        HTTP_X_CSRFTOKEN=csrf,
        HTTP_ORIGIN="https://evil.example.test",
    )

    assert response.status_code == 403
    assert response["Content-Type"].startswith("application/problem+json")
    assert json.loads(response.content)["type"] == "urn:traiding:error:csrf-failed"
    assert Job.objects.count() == 0


def test_sources_contract_lists_twelve_data_without_exposing_credentials() -> None:
    response = APIClient().get("/api/v1/sources")

    assert response.status_code == 200
    assert response.data["primary"] == "ALPACA"
    assert {source["id"] for source in response.data["sources"]} == {"ALPACA", "TWELVE_DATA"}
    assert all(
        "api_key" not in source and "secret" not in source for source in response.data["sources"]
    )


def test_source_test_route_reports_unconfigured_twelve_data_without_secret_data() -> None:
    response = APIClient().post("/api/v1/sources/TWELVE_DATA/test", {}, format="json")

    assert response.status_code == 200
    assert response.data["id"] == "TWELVE_DATA"
    assert response.data["test_status"] == "NOT_CONFIGURED"
    assert "TWELVE_DATA_API_KEY" not in response.content.decode()
