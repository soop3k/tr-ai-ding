from datetime import timedelta
from uuid import uuid4

from django.utils import timezone

import pytest
from rest_framework.test import APIClient

from jobs.models import Job, Outbox
from market_data.models import SourceStatus

from .test_market_data_reads import assert_response_matches_schema

pytestmark = [pytest.mark.django_db, pytest.mark.contract]


@pytest.fixture
def configured(settings):
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": False}
    settings.MARKET_DATA_ALPACA_FEED = "sip"


def test_alpaca_test_queues_one_job_without_an_inline_success(configured):
    client = APIClient()
    key = str(uuid4())
    url = "/api/v1/sources/ALPACA/test"

    for _ in range(2):
        response = client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY=key)
        assert response.status_code == 202
        assert response["Location"] == response.data["status_url"]
        assert response.data["status"] == "PENDING"

    equivalent = client.post(url, {}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
    assert equivalent.data["job_id"] == response.data["job_id"]
    assert client.get(response.data["status_url"]).data["job_type"] == "SOURCE_TEST"
    assert_response_matches_schema(client, "/api/v1/sources/{source_id}/test", response, "post")
    assert (
        client.post(url, {"feed": "iex"}, format="json", HTTP_IDEMPOTENCY_KEY=key).status_code
        == 400
    )
    assert client.post(url, {}, format="json").status_code == 400
    command = Outbox.objects.get(topic="system.commands").payload
    assert command["message_type"] == "TestMarketDataSource"
    assert command["payload"]["job_id"] == response.data["job_id"]
    assert Job.objects.get().payload == {"provider": "ALPACA", "feed": "sip"}


def test_alpaca_unconfigured_does_not_queue_a_test(settings):
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": False, "TWELVE_DATA": False}
    response = APIClient().post(
        "/api/v1/sources/ALPACA/test", {}, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4())
    )
    assert response.status_code == 503
    assert response.data["type"] == "urn:traiding:error:provider-not-configured"
    assert not Job.objects.exists()
    assert not Outbox.objects.exists()


def test_get_sources_exposes_stale_observation_without_raw_provider_error(configured):
    SourceStatus.objects.create(
        provider="ALPACA",
        feed="sip",
        status=SourceStatus.Status.DOWN,
        checked_at=timezone.now() - timedelta(days=2),
        latency_ms=300,
        error_code="AUTHENTICATION_FAILED",
        error_message="raw-provider-secret",
    )
    client = APIClient()
    reply = client.get("/api/v1/sources")

    assert reply.status_code == 200
    assert reply.data["sources"][0]["status"] == "DOWN"
    assert reply.data["sources"][0]["stale"]
    assert reply.data["sources"][0]["error_code"] == "AUTHENTICATION_FAILED"
    assert "raw-provider-secret" not in reply.content.decode()
    assert_response_matches_schema(client, "/api/v1/sources", reply)
