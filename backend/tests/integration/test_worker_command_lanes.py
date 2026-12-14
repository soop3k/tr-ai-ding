from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from uuid import uuid4

import pytest
from faststream.kafka import KafkaBroker
from rest_framework.test import APIClient

from jobs.command_routing import LEGACY_COMMANDS, MARKET_COMMANDS, PYTHON_COMMANDS
from jobs.models import Inbox, Job, JobAttempt, Outbox
from jobs.worker import JobWorker
from messaging.consumer import register_job_consumer
from messaging.outbox import OutboxPublisherAdapter
from test_technical_analysis_worker import _queued_run

pytestmark = pytest.mark.integration


def test_new_commands_use_their_lane_and_legacy_messages_still_execute(
    infrastructure, settings, monkeypatch
):
    """Run the actual publisher, subscriptions and Python-only flows with no vendor calls."""
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": True, "TWELVE_DATA": True}
    monkeypatch.setenv("CREWAI_DISABLE_VERSION_CHECK", "true")
    monkeypatch.setenv("CREWAI_DISABLE_TELEMETRY", "true")
    client = APIClient()

    def create(path, body):
        response = client.post(path, body, format="json", HTTP_IDEMPOTENCY_KEY=str(uuid4()))
        assert response.status_code == 202
        return Job.objects.get(pk=response.data["job_id"])

    settings.JOB_DOMAIN_LANES_ENABLED = False
    legacy_probe = create("/api/v1/sources/ALPACA/test", {})
    settings.JOB_DOMAIN_LANES_ENABLED = True
    market_probe = create("/api/v1/sources/TWELVE_DATA/test", {})
    diagnostic = create("/api/v1/system/diagnostics/jobs", {"mode": "SUCCESS"})
    _, technical, _ = _queued_run()
    # Both commands must still resolve safely if the credentials are removed before delivery.
    settings.MARKET_DATA_PROVIDER_CONFIGURED = {"ALPACA": False, "TWELVE_DATA": False}
    expected = {
        legacy_probe: (LEGACY_COMMANDS, Job.Status.FAILED),
        market_probe: (MARKET_COMMANDS, Job.Status.FAILED),
        diagnostic: (LEGACY_COMMANDS, Job.Status.COMPLETED),
        technical: (PYTHON_COMMANDS, Job.Status.COMPLETED),
    }
    for job, (topic, _) in expected.items():
        assert Outbox.objects.get(message_id=job.active_message_id).topic == topic

    wrong_lane = JobWorker(worker_id="wrong-lane", command_topic=MARKET_COMMANDS)
    assert wrong_lane.claim(technical.active_message_id) is None
    assert not Inbox.objects.exists()
    assert not JobAttempt.objects.exists()

    async def execute():
        async with AsyncExitStack() as stack:
            publisher_broker = await stack.enter_async_context(KafkaBroker(infrastructure["kafka"]))
            for topic in (LEGACY_COMMANDS, MARKET_COMMANDS, PYTHON_COMMANDS):
                broker = await stack.enter_async_context(KafkaBroker(infrastructure["kafka"]))
                register_job_consumer(
                    broker, JobWorker(worker_id=topic, command_topic=topic), topic=topic
                )
                await broker.start()

            assert await OutboxPublisherAdapter(publisher_broker).publish_once() == len(expected)
            async with asyncio.timeout(45):
                messages = [job.active_message_id for job in expected]
                while await Inbox.objects.filter(message_id__in=messages).acount() < len(messages):
                    await asyncio.sleep(0.1)

    asyncio.run(execute())
    for job, (topic, status) in expected.items():
        job.refresh_from_db()
        assert job.status == status
        assert JobAttempt.objects.get(job=job).worker_id == topic
        assert Inbox.objects.filter(message_id=job.active_message_id).count() == 1
    assert legacy_probe.error_code == market_probe.error_code == "PROVIDER_NOT_CONFIGURED"


def test_python_delivery_progresses_while_full_analysis_waits_for_model(
    infrastructure, settings, monkeypatch
):
    """Prove deployed subscriber topology, not only direct database admission."""
    from threading import Event

    from asgiref.sync import sync_to_async

    from jobs.command_routing import ANALYSIS_COMMANDS
    from test_ai_analysis_worker import _configure, _full_request, _reply, _role, _submit

    model_started, release = Event(), Event()

    def model(_route, messages, *_args):
        model_started.set()
        assert release.wait(25), "Python side did not finish in time"
        return _reply(_role(messages))

    _configure(settings, monkeypatch, model)
    settings.JOB_LANE_LIMITS_ENABLED = True
    settings.JOB_DOMAIN_LANES_ENABLED = True
    settings.JOB_PYTHON_CONCURRENCY = 2
    settings.JOB_LLM_CONCURRENCY = 1
    full = _submit(_full_request()).job

    async def execute():
        broker = KafkaBroker(infrastructure["kafka"])
        for topic in (ANALYSIS_COMMANDS, PYTHON_COMMANDS):
            register_job_consumer(broker, JobWorker(command_topic=topic), topic=topic)
        async with broker:
            await broker.start()
            publisher = OutboxPublisherAdapter(broker)
            assert await publisher.publish_once() == 1
            try:
                assert await asyncio.to_thread(model_started.wait, 15)
                _, technical, _ = await sync_to_async(_queued_run, thread_sensitive=True)("MSFT")
                assert await publisher.publish_once() == 1
                async with asyncio.timeout(12):
                    while technical.status != Job.Status.COMPLETED:
                        assert technical.status in {Job.Status.PENDING, Job.Status.RUNNING}
                        await asyncio.sleep(0.1)
                        await technical.arefresh_from_db()
                await full.arefresh_from_db()
                assert full.status == Job.Status.RUNNING
            finally:
                release.set()
            async with asyncio.timeout(20):
                while not await Inbox.objects.filter(message_id=full.active_message_id).aexists():
                    await asyncio.sleep(0.1)

    asyncio.run(execute())
    full.refresh_from_db()
    assert full.status == Job.Status.COMPLETED
