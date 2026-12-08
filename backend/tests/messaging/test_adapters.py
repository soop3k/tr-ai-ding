from __future__ import annotations

import asyncio
import traceback
from dataclasses import dataclass, field
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, get_type_hints
from uuid import uuid4

import pytest
from aiokafka import TopicPartition
from django.db import IntegrityError
from django.utils import timezone
from faststream.kafka.message import KafkaAckableMessage
from faststream.message import AckStatus
from opentelemetry.trace import StatusCode
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from rest_framework.test import APIClient

from messaging.consumer import (
    JobConsumerAdapter,
    invalid_command_count,
    register_job_consumer,
)
from messaging.outbox import OutboxPublisherAdapter, OutboxRecord
from jobs.models import Inbox, Job, Outbox
from jobs.worker import JobWorker


pytestmark = [pytest.mark.django_db, pytest.mark.unit]


@dataclass
class FakeBroker:
    published: list[dict] = field(default_factory=list)
    fail: bool = False

    async def publish(self, **kwargs):
        if self.fail:
            raise RuntimeError("broker unavailable")
        self.published.append(kwargs)


@dataclass
class FakeStore:
    records: list[OutboxRecord]
    published: list[str] = field(default_factory=list)

    async def pending(self, limit: int):
        return [record for record in self.records if record.message_id not in self.published][
            :limit
        ]

    async def mark_published(self, message_id: str):
        self.published.append(message_id)


def valid_command() -> dict[str, Any]:
    return {
        "message_id": str(uuid4()),
        "message_type": "RunSystemDiagnostic",
        "message_kind": "COMMAND",
        "schema_version": 1,
        "correlation_id": str(uuid4()),
        "causation_id": None,
        "timestamp": "2026-12-07T00:00:00Z",
        "source": "system",
        "payload": {
            "job_id": str(uuid4()),
            "generation": 1,
            "attempt_in_generation": 1,
            "mode": "SUCCESS",
        },
    }


def test_publisher_preserves_message_key_body_and_trace_headers():
    message_id = str(uuid4())
    record = OutboxRecord(
        message_id=message_id,
        topic="system.commands",
        key="job-1",
        body={"message_id": message_id, "payload": {"job_id": "job-1"}},
        headers={"traceparent": "00-trace", "x-correlation-id": "corr-1"},
    )
    broker = FakeBroker()
    store = FakeStore([record])

    asyncio.run(OutboxPublisherAdapter(broker, store).publish_once())

    published = broker.published[0]
    assert published["topic"] == record.topic
    assert isinstance(published["key"], bytes)
    assert published["key"].decode("utf-8") == record.key
    assert published["message"] == record.body
    assert published["headers"] == record.headers
    assert store.published == [message_id]


@pytest.mark.parametrize(
    "saved_traceparent", ["00-" + "a" * 32 + "-" + "b" * 16 + "-01", "invalid"]
)
def test_publisher_span_uses_saved_w3c_context(saved_traceparent: str) -> None:
    headers = {"traceparent": saved_traceparent, "x-correlation-id": "corr-1"}
    record = OutboxRecord("message-1", "system.commands", "job-1", {}, headers)
    broker = FakeBroker()
    publisher = OutboxPublisherAdapter(broker, FakeStore([record]))
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    publisher.tracer = provider.get_tracer("traiding.outbox")
    try:
        with publisher.tracer.start_as_current_span("ambient") as ambient:
            assert asyncio.run(publisher.publish_once()) == 1
        (span,) = (span for span in exporter.get_finished_spans() if span.name == "outbox.publish")

        assert span.context is not None
        assert span.parent is not None
        if saved_traceparent == "invalid":
            assert span.parent == ambient.get_span_context()
        else:
            assert span.context.trace_id == int("a" * 32, 16)
            assert span.parent.span_id == int("b" * 16, 16)
            assert span.parent.is_remote
        assert span.attributes == {
            "messaging.system": "kafka",
            "messaging.destination.name": record.topic,
        }
        assert broker.published[0]["headers"] == headers
    finally:
        provider.shutdown()


def test_publisher_marks_published_only_after_successful_send():
    message_id = str(uuid4())
    record = OutboxRecord(message_id, "system.commands", "job-1", {}, {})
    broker = FakeBroker(fail=True)
    store = FakeStore([record])

    with pytest.raises(RuntimeError, match="broker unavailable"):
        asyncio.run(OutboxPublisherAdapter(broker, store).publish_once())

    assert store.published == []


def test_publisher_exports_safe_error_when_broker_raise_contains_private_data() -> None:
    marker = "poc03-private-broker-marker"
    failure = RuntimeError(f"broker publish failed with credentials {marker}")

    class RejectingBroker:
        async def publish(self, **kwargs: Any) -> None:
            raise failure

    store = FakeStore([OutboxRecord("message-1", "system.commands", "job-1", {}, {})])
    publisher = OutboxPublisherAdapter(RejectingBroker(), store)
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    publisher.tracer = provider.get_tracer("traiding.outbox")
    try:
        with pytest.raises(RuntimeError) as raised:
            asyncio.run(publisher.publish_once())

        assert raised.value is failure
        assert store.published == []
        (span,) = exporter.get_finished_spans()
        assert span.name == "outbox.publish"
        assert span.status.status_code is StatusCode.ERROR
        exported = span.to_json()
        assert marker not in exported
        assert str(failure) not in exported
        assert span.status.description is None
        assert not span.events
    finally:
        provider.shutdown()


@dataclass
class FakeMessage:
    events: list[str] = field(default_factory=list)

    async def ack(self):
        self.events.append("ack")


@dataclass
class FakeWorker:
    events: list[str] = field(default_factory=list)

    async def process_message(self, body: dict[str, Any], headers: dict[str, str]) -> bool:
        self.events.append("commit")
        return True


@dataclass
class FailingWorker:
    async def process_message(self, body, headers):
        raise RuntimeError("transient worker failure")


def test_consumer_acks_only_after_worker_transaction_commits():
    worker = FakeWorker()
    message = FakeMessage(worker.events)
    body = valid_command()

    asyncio.run(JobConsumerAdapter(worker).handle(body, message))

    assert worker.events == ["commit", "ack"]


def test_consumer_classifies_malformed_record_and_acks_without_processing():
    worker = FakeWorker()
    message = FakeMessage(worker.events)
    malformed = {"message_id": "not-a-uuid", "payload": {"job_id": "not-a-uuid"}}

    asyncio.run(JobConsumerAdapter(worker).handle(malformed, message))

    assert worker.events == ["ack"]


def test_consumer_counts_malformed_record_and_logs_sanitized_delivery_position():
    worker = FakeWorker()
    message = FakeMessage(worker.events)
    message.topic = "system.commands"
    message.partition = 2
    message.offset = 17

    before = invalid_command_count()
    asyncio.run(JobConsumerAdapter(worker).handle({"message_id": "not-a-uuid"}, message))

    assert invalid_command_count() == before + 1
    assert worker.events == ["ack"]


def test_consumer_leaves_transient_processing_error_unacknowledged():
    message = FakeMessage()

    with pytest.raises(RuntimeError, match="transient worker failure"):
        asyncio.run(JobConsumerAdapter(FailingWorker()).handle(valid_command(), message))

    assert message.events == []


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("stage", ["claim", "finalize"])
def test_consumer_exports_safe_error_and_leaves_failed_delivery_unacknowledged(
    monkeypatch: pytest.MonkeyPatch, stage: str
) -> None:
    job, command = persisted_command()
    worker = JobWorker(worker_id="test-worker")
    consumer = JobConsumerAdapter(worker)
    delivery = FakeMessage()
    marker = "poc03-private-worker-db-marker"
    failure = IntegrityError(marker)
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    worker.tracer = provider.get_tracer("traiding.worker")
    consumer.tracer = provider.get_tracer("traiding.kafka")

    def fail_write(*args: object, **kwargs: object) -> None:
        raise failure

    async def succeed(*args: object, **kwargs: object) -> dict[str, str]:
        return {"status": "SUCCEEDED"}

    if stage == "claim":
        monkeypatch.setattr(worker, "claim", fail_write)
    else:
        monkeypatch.setattr(worker, "_run_flow", succeed)
        monkeypatch.setattr(worker, "_terminal_event", fail_write)

    try:
        with pytest.raises(IntegrityError) as raised:
            asyncio.run(consumer.handle(command.payload, delivery))

        assert raised.value is failure
        assert delivery.events == []
        assert not Inbox.objects.filter(message_id=command.message_id).exists()
        job.refresh_from_db()
        assert job.status == (Job.Status.PENDING if stage == "claim" else Job.Status.RUNNING)

        spans = exporter.get_finished_spans()
        expected = {"kafka.consume", "worker.process"} if stage == "finalize" else {"kafka.consume"}
        assert {span.name for span in spans} == expected
        assert marker not in "".join(span.to_json() for span in spans)
        for span in spans:
            assert span.status.status_code is StatusCode.ERROR
            assert span.status.description is None
            assert not span.events
    finally:
        provider.shutdown()


def test_valid_record_after_malformed_record_reaches_worker():
    worker = FakeWorker()
    malformed_message = FakeMessage(worker.events)
    valid_message = FakeMessage(worker.events)
    malformed = {"message_id": "not-a-uuid"}
    valid = valid_command()

    asyncio.run(JobConsumerAdapter(worker).handle(malformed, malformed_message))
    asyncio.run(JobConsumerAdapter(worker).handle(valid, valid_message))

    assert worker.events == ["ack", "commit", "ack"]


def test_registered_consumer_uses_faststream_kafka_message_injection_contract():
    class SubscriberBroker:
        def subscriber(self, *_args, **_kwargs):
            self.subscriber_kwargs = _kwargs

            def register(handler):
                self.handler = handler
                return handler

            return register

    broker = SubscriberBroker()
    register_job_consumer(broker, FakeWorker())
    hints = get_type_hints(broker.handler)

    assert hints["body"] == dict[str, Any]
    assert hints["message"].__module__ == "faststream.kafka.message"
    assert hints["message"].__name__ == "KafkaMessage"
    assert broker.subscriber_kwargs["group_id"] == "traiding.system.diagnostics.v1"


def test_registered_consumer_exports_safe_error_and_rewinds_failed_delivery() -> None:
    marker = "poc03-private-subscriber-marker"
    events: list[object] = []
    topic = "system.commands"
    command = valid_command()

    class FailingWorker:
        async def process_message(self, body, headers):
            try:
                raise ValueError(f"private cause {marker}")
            except ValueError as exc:
                raise IntegrityError(f"private failure {marker}") from exc

    class ManualConsumer:
        async def commit(self):
            events.append("commit")

        def seek(self, partition, offset):
            events.append((partition, offset))

    class SubscriberBroker:
        def subscriber(self, *args, **kwargs):
            return lambda handler: handler

    delivery = KafkaAckableMessage(
        SimpleNamespace(topic=topic, partition=2, offset=17),
        command,
        consumer=ManualConsumer(),
    )
    handler = register_job_consumer(SubscriberBroker(), FailingWorker())

    with pytest.raises(Exception) as raised:
        asyncio.run(handler(command, delivery))

    assert events == [(TopicPartition(topic, 2), 17)]
    assert delivery.committed is AckStatus.NACKED
    formatted = "".join(traceback.format_exception(raised.value))
    assert marker not in formatted
    assert type(raised.value) is RuntimeError
    assert str(raised.value) == "Diagnostic command processing failed"
    assert raised.value.__cause__ is None
    assert raised.value.__context__ is None


def test_duplicate_delivery_still_acks_after_inbox_detection():
    worker = FakeWorker()
    message = FakeMessage(worker.events)
    body = valid_command()

    asyncio.run(JobConsumerAdapter(worker).handle(body, message))
    asyncio.run(JobConsumerAdapter(worker).handle(body, message))

    assert worker.events == ["commit", "ack", "commit", "ack"]


@pytest.mark.django_db(transaction=True)
def test_consumer_leaves_same_running_command_unresolved() -> None:
    job, command = persisted_command()
    worker = JobWorker(worker_id="test-worker")
    assert worker.claim(command.message_id) is not None
    delivery = FakeMessage()

    asyncio.run(JobConsumerAdapter(worker).handle(command.payload, delivery))

    assert delivery.events == []
    assert not Inbox.objects.filter(message_id=command.message_id).exists()
    job.refresh_from_db()
    assert job.status == Job.Status.RUNNING


@pytest.mark.django_db(transaction=True)
def test_consumer_leaves_expired_claim_unresolved(monkeypatch: pytest.MonkeyPatch) -> None:
    job, command = persisted_command()
    worker = JobWorker(worker_id="test-worker")
    delivery = FakeMessage()

    async def expire_lease(*args: object, **kwargs: object) -> dict[str, str]:
        await Job.objects.filter(pk=job.pk).aupdate(
            lease_until=timezone.now() - timedelta(seconds=1)
        )
        return {"status": "SUCCEEDED"}

    monkeypatch.setattr(worker, "_run_flow", expire_lease)

    asyncio.run(JobConsumerAdapter(worker).handle(command.payload, delivery))

    assert delivery.events == []
    assert not Inbox.objects.filter(message_id=command.message_id).exists()
    job.refresh_from_db()
    assert job.status == Job.Status.RUNNING


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("stale", [False, True], ids=["completed-duplicate", "stale"])
def test_consumer_acks_after_durable_resolution(stale: bool) -> None:
    job, command = persisted_command()
    worker = JobWorker(worker_id="test-worker")
    if stale:
        Job.objects.filter(pk=job.pk).update(generation=job.generation + 1)
        expected = Inbox.Outcome.IGNORED
    else:
        assert worker.run_once() is True
        expected = Inbox.Outcome.COMPLETED

    class CheckedDelivery(FakeMessage):
        async def ack(self) -> None:
            rows = Inbox.objects.filter(message_id=command.message_id)
            _, actual = await rows.values_list("pk", "outcome").aget()
            assert actual == expected
            await super().ack()

    delivery = CheckedDelivery()
    asyncio.run(JobConsumerAdapter(worker).handle(command.payload, delivery))

    assert delivery.events == ["ack"]
    assert Inbox.objects.filter(message_id=command.message_id).count() == 1


def persisted_command() -> tuple[Job, Outbox]:
    response = APIClient().post(
        "/api/v1/system/jobs/diagnostic",
        {"mode": "SUCCESS"},
        format="json",
        HTTP_IDEMPOTENCY_KEY=str(uuid4()),
    )
    job = Job.objects.get(pk=response.data["job_id"])
    return job, Outbox.objects.get(message_id=job.active_message_id)
