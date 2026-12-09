from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from jobs import application
from jobs.models import Inbox, Job, JobAttempt, Outbox
from jobs.worker import CONSUMER_NAME, JobWorker
from messaging.consumer import JobConsumerAdapter


pytestmark = pytest.mark.integration


@dataclass
class Delivery:
    acknowledgements: int = 0

    async def ack(self) -> None:
        self.acknowledgements += 1


@dataclass
class KafkaDelivery:
    message: Any
    acknowledgements: int = 0
    headers: dict[str, str] | None = None

    @property
    def topic(self) -> str:
        return str(self.message.topic)

    @property
    def partition(self) -> int:
        return int(self.message.partition)

    @property
    def offset(self) -> int:
        return int(self.message.offset)

    async def ack(self) -> None:
        self.acknowledgements += 1


def create_job(mode: str = "SUCCESS") -> Job:
    response = APIClient().post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": mode},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    assert response.status_code == 202
    return Job.objects.get(pk=response.data["job_id"])


def test_job_and_outbox_are_committed_at_the_same_database_boundary() -> None:
    job = create_job()

    assert Job.objects.filter(pk=job.pk).exists()
    assert Outbox.objects.filter(message_id=job.active_message_id).values_list(
        "message_key", flat=True
    ).get() == str(job.pk)


def test_outbox_insert_failure_rolls_back_the_job_insert() -> None:
    def fail_outbox_insert(**_kwargs: object) -> Outbox:
        raise IntegrityError("simulated outbox constraint failure")

    original_create = application.Outbox.objects.create
    application.Outbox.objects.create = fail_outbox_insert  # type: ignore[method-assign]
    try:
        with pytest.raises(IntegrityError, match="simulated outbox constraint failure"):
            application.accept_diagnostic(mode="SUCCESS", idempotency_key=uuid4())
    finally:
        application.Outbox.objects.create = original_create  # type: ignore[method-assign]

    assert Job.objects.count() == 0
    assert Outbox.objects.count() == 0


def test_duplicate_delivery_is_acked_but_creates_only_one_execution_and_effect() -> None:
    job = create_job()
    command = Outbox.objects.get(message_id=job.active_message_id)
    delivery = Delivery()
    adapter = JobConsumerAdapter(JobWorker(worker_id="integration-worker"))

    asyncio.run(adapter.handle(command.payload, delivery))
    asyncio.run(adapter.handle(command.payload, delivery))

    job.refresh_from_db()
    assert delivery.acknowledgements == 2
    assert job.status == Job.Status.COMPLETED
    assert JobAttempt.objects.filter(job=job).count() == 1
    assert (
        Inbox.objects.filter(message_id=command.message_id, consumer_name=CONSUMER_NAME).count()
        == 1
    )
    assert Outbox.objects.filter(message_key=str(job.pk), topic="system.events").count() == 1


def test_stale_generation_is_fenced_and_acknowledged_without_execution() -> None:
    job = create_job()
    command = Outbox.objects.get(message_id=job.active_message_id)
    Job.objects.filter(pk=job.pk).update(generation=job.generation + 1)
    delivery = Delivery()

    asyncio.run(
        JobConsumerAdapter(JobWorker(worker_id="integration-worker")).handle(
            command.payload, delivery
        )
    )

    assert delivery.acknowledgements == 1
    assert JobAttempt.objects.filter(job=job).count() == 0
    assert (
        Inbox.objects.get(message_id=command.message_id, consumer_name=CONSUMER_NAME).outcome
        == Inbox.Outcome.IGNORED
    )


def test_kafka_container_accepts_a_real_message(infrastructure: dict[str, str]) -> None:
    topic = f"traiding.integration.{uuid4()}"
    bootstrap = infrastructure["kafka"]

    async def round_trip() -> bytes:
        consumer = AIOKafkaConsumer(
            topic,
            bootstrap_servers=bootstrap,
            group_id=f"integration-{uuid4()}",
            auto_offset_reset="earliest",
        )
        producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
        await consumer.start()
        await producer.start()
        try:
            await producer.send_and_wait(topic, b"testcontainers-kafka")
            message = await asyncio.wait_for(consumer.getone(), timeout=10)
            return message.value
        finally:
            await producer.stop()
            await consumer.stop()

    assert asyncio.run(round_trip()) == b"testcontainers-kafka"


def test_production_command_crosses_real_kafka_and_completes_job(
    infrastructure: dict[str, str],
) -> None:
    job = create_job()
    command = Outbox.objects.get(message_id=job.active_message_id)
    bootstrap = infrastructure["kafka"]

    async def deliver() -> KafkaDelivery:
        consumer = AIOKafkaConsumer(
            "system.commands",
            bootstrap_servers=bootstrap,
            group_id=f"integration-worker-{uuid4()}",
            auto_offset_reset="earliest",
        )
        producer = AIOKafkaProducer(bootstrap_servers=bootstrap)
        await consumer.start()
        await producer.start()
        try:
            sent = await producer.send_and_wait(
                "system.commands",
                json.dumps(command.payload).encode("utf-8"),
                key=str(command.message_key).encode("utf-8"),
            )
            # The session broker may contain another scenario's earlier records.
            async with asyncio.timeout(10):
                while True:
                    message = await consumer.getone()
                    if (message.partition, message.offset) == (sent.partition, sent.offset):
                        break
            delivery = KafkaDelivery(message=message)
            await JobConsumerAdapter(JobWorker(worker_id="kafka-integration-worker")).handle(
                json.loads(message.value), delivery
            )
            return delivery
        finally:
            await producer.stop()
            await consumer.stop()

    delivery = asyncio.run(deliver())
    job.refresh_from_db()
    assert delivery.acknowledgements == 1
    assert job.status == Job.Status.COMPLETED
    assert JobAttempt.objects.filter(job=job).count() == 1
