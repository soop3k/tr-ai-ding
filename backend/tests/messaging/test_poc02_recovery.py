from __future__ import annotations

import asyncio
import os
import sys
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager
from datetime import timedelta
from threading import get_ident
from typing import Any, TypeVar
from urllib.parse import urlparse
from uuid import uuid4

import pytest
from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.admin import AIOKafkaAdminClient
from asgiref.sync import sync_to_async
from django.core.management import call_command
from django.db import IntegrityError, connections
from django.utils import timezone
from faststream.kafka import KafkaBroker
from faststream.kafka.message import KafkaAckableMessage
from pytest_django.plugin import DjangoDbBlocker

from diagnostics import flow
from jobs import worker as worker_module
from jobs.application import accept_diagnostic, retry_diagnostic
from jobs.models import Inbox, Job, JobAttempt, JobStep, Outbox
from jobs.worker import CONSUMER_NAME, JobWorker
from messaging.consumer import register_job_consumer
from tests.b1 import conftest as b1_fixtures
from tests.b1.conftest import AsyncBoundary, KafkaService, ThreadBoundary

pytestmark = pytest.mark.integration
b1_kafka = b1_fixtures.b1_kafka
b1_postgres = b1_fixtures.b1_postgres
async_boundary = b1_fixtures.async_boundary

TOPIC = "system.commands"
GROUP = "traiding.system.diagnostics.v1"
T = TypeVar("T")
db = sync_to_async


@pytest.fixture
def postgres(b1_postgres: str, django_db_blocker: DjangoDbBlocker) -> Iterator[None]:
    """Point the real worker's Django connections at the isolated B1 database."""
    url = urlparse(b1_postgres)
    default = connections.databases["default"]
    database = {
        **default,
        "ENGINE": "django.db.backends.postgresql",
        "NAME": url.path.removeprefix("/"),
        "USER": url.username,
        "PASSWORD": url.password,
        "HOST": url.hostname,
        "PORT": url.port,
    }

    def replace(settings: dict[str, object]) -> None:
        connections.close_all()
        connections.databases["default"] = settings
        if hasattr(connections._connections, "default"):
            del connections._connections.default

    # Reset both the pytest thread and the worker's thread-sensitive ORM connection.
    with django_db_blocker.unblock():
        replace(database)
        asyncio.run(db(replace)(database))
        try:
            yield
        finally:
            asyncio.run(db(replace)(default))
            replace(default)


@asynccontextmanager
async def subscriber(kafka: KafkaService, worker: JobWorker) -> AsyncIterator[KafkaBroker]:
    broker = KafkaBroker(kafka.bootstrap_servers, graceful_timeout=1)
    register_job_consumer(broker, worker)
    async with broker:
        await broker.start()
        yield broker


@asynccontextmanager
async def kafka_io(kafka: KafkaService) -> AsyncIterator[tuple[KafkaBroker, AIOKafkaAdminClient]]:
    await kafka.create_topic(TOPIC, partitions=3)
    admin = AIOKafkaAdminClient(bootstrap_servers=kafka.bootstrap_servers)
    async with KafkaBroker(kafka.bootstrap_servers) as producer:
        try:
            await admin.start()
            yield producer, admin
        finally:
            await admin.close()


async def committed(admin: AIOKafkaAdminClient, partition: int) -> int:
    tp = TopicPartition(TOPIC, partition)
    offset = (await admin.list_consumer_group_offsets(GROUP, partitions=[tp])).get(tp)
    return -1 if offset is None else offset.offset


async def eventually(read: Callable[[], Awaitable[T]], expected: T, *, timeout: float = 10) -> None:
    async with asyncio.timeout(timeout):
        actual = await read()
        while actual != expected:
            await asyncio.sleep(0.05)
            actual = await read()


def new_job() -> tuple[Job, Outbox]:
    job = accept_diagnostic(mode="SUCCESS", idempotency_key=uuid4()).job
    return job, Outbox.objects.get(message_id=job.active_message_id)


async def send(producer: KafkaBroker, command: Outbox, partition: int) -> None:
    await producer.publish(
        command.payload,
        topic=TOPIC,
        key=command.message_key.encode(),
        headers=command.headers,
        partition=partition,
    )


def inbox(command: Outbox) -> str | None:
    return (
        Inbox.objects.filter(message_id=command.message_id, consumer_name=CONSUMER_NAME)
        .values_list("outcome", flat=True)
        .first()
    )


def expire_lease(job: Job) -> None:
    updated = Job.objects.filter(pk=job.pk, status=Job.Status.RUNNING).update(
        lease_until=timezone.now() - timedelta(seconds=1)
    )
    assert updated == 1


def terminal_events(job: Job) -> list[dict[str, object]]:
    return list(
        Outbox.objects.filter(message_key=str(job.pk), topic="system.events")
        .order_by("created_at")
        .values_list("payload", flat=True)
    )


def assert_complete(job: Job, command: Outbox, *, attempts: int = 1) -> None:
    job.refresh_from_db()
    assert job.status == Job.Status.COMPLETED
    assert job.result == {"check": "SHA256", "checksum": flow.EXPECTED_CHECKSUM}
    assert inbox(command) == Inbox.Outcome.COMPLETED
    assert JobAttempt.objects.filter(job=job).count() == attempts
    completed = [
        event
        for event in terminal_events(job)
        if event["message_type"] == "SystemDiagnosticCompleted"
    ]
    assert len(completed) == 1
    assert completed[0]["causation_id"] == str(command.message_id)


def test_three_partitions_progress_with_flow_blocked_off_loop(
    postgres: None,
    b1_kafka: KafkaService,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    jobs = [new_job() for _ in range(3)]
    boundaries = {str(job.correlation_id): ThreadBoundary(timeout=15) for job, _ in jobs}
    event_loop_thread = get_ident()
    kickoff = flow._kickoff

    def pause_each(state: flow._DiagnosticState) -> flow.FlowOutcome:
        assert get_ident() != event_loop_thread
        boundaries[state.correlation_id].pause()
        return kickoff(state)

    monkeypatch.setattr(flow, "_kickoff", pause_each)

    async def exercise() -> None:
        async with (
            kafka_io(b1_kafka) as (producer, admin),
            subscriber(b1_kafka, JobWorker()),
        ):
            try:
                for partition, (_, command) in enumerate(jobs):
                    await send(producer, command, partition)
                # All three entries must be reached before any kickoff is released.
                async with asyncio.timeout(10):
                    await asyncio.gather(
                        *(
                            asyncio.to_thread(boundary.wait_until_reached)
                            for boundary in boundaries.values()
                        )
                    )
                    # The loop can still query Kafka and PostgreSQL while all Flow threads wait.
                    offsets = tuple(await asyncio.gather(*(committed(admin, p) for p in range(3))))
                    assert offsets == (-1, -1, -1)
                    for _, command in jobs:
                        assert await db(inbox)(command) is None
            finally:
                for boundary in boundaries.values():
                    boundary.release()

            async def offsets_after_release() -> tuple[int, ...]:
                return tuple(await asyncio.gather(*(committed(admin, p) for p in range(3))))

            await eventually(offsets_after_release, (1, 1, 1))
            for job, command in jobs:
                await db(assert_complete)(job, command)
            print("POC02 all three Flows held; committed offsets=(-1,-1,-1)->(1,1,1)")

    asyncio.run(exercise())


def test_finalize_rollback_keeps_later_offset_behind_unresolved_record(
    postgres: None,
    b1_kafka: KafkaService,
    monkeypatch: pytest.MonkeyPatch,
    async_boundary: AsyncBoundary,
) -> None:
    job, command = new_job()
    following_job, following_command = new_job()
    rolled_back = asyncio.Event()
    release = asyncio.Event()
    finalize = JobWorker.finalize_success

    def fail_insert(*args: object, **kwargs: object) -> None:
        raise IntegrityError("injected terminal outbox insert failure")

    def fail_first(
        self: JobWorker,
        claimed: worker_module.ClaimedAttempt,
        result: dict[str, str],
        *,
        step_result: dict[str, Any] | None = None,
        duration_ms: int = 0,
    ) -> bool:
        if claimed.message_id != command.message_id:
            return finalize(
                self,
                claimed,
                result,
                step_result=step_result,
                duration_ms=duration_ms,
            )
        with monkeypatch.context() as patch:
            patch.setattr(JobWorker, "_terminal_event", staticmethod(fail_insert))
            return finalize(
                self,
                claimed,
                result,
                step_result=step_result,
                duration_ms=duration_ms,
            )

    class CheckpointWorker(JobWorker):
        async def process_message(
            self, body: dict[str, Any], headers: dict[str, str] | None = None
        ) -> bool | None:
            try:
                if body["message_id"] == str(following_command.message_id):
                    await async_boundary.pause()
                return await super().process_message(body, headers)
            except IntegrityError:
                rolled_back.set()
                await release.wait()
                raise

    def assert_rolled_back() -> None:
        job.refresh_from_db()
        assert job.status == Job.Status.RUNNING
        assert job.result is None
        assert inbox(command) is None
        assert terminal_events(job) == []
        assert JobAttempt.objects.get(job=job).status == JobAttempt.Status.RUNNING
        assert JobStep.objects.get(job=job).status == JobStep.Status.RUNNING

    monkeypatch.setattr(JobWorker, "finalize_success", fail_first)

    async def exercise() -> None:
        async with (
            kafka_io(b1_kafka) as (producer, admin),
            subscriber(b1_kafka, CheckpointWorker()),
        ):
            try:
                await send(producer, command, 0)
                await send(producer, following_command, 0)
                await asyncio.wait_for(rolled_back.wait(), 10)
                await db(assert_rolled_back)()
                assert await committed(admin, 0) == -1
                await db(expire_lease)(job)
                await db(call_command)("reap_expired_leases")
                # Redelivery can now recognize the durable lease resolution.
                release.set()
                await async_boundary.wait_until_reached()
                before_following = await committed(admin, 0)
            finally:
                release.set()
                async_boundary.release()
            await eventually(lambda: committed(admin, 0), 2)
            await db(assert_complete)(following_job, following_command)
            print(f"POC02 rollback offset before later record={before_following} final=2")
            assert before_following == 1, "Later record committed past an unacknowledged offset"

    asyncio.run(exercise())


def test_restart_redelivers_committed_effect_when_ack_was_interrupted(
    postgres: None,
    b1_kafka: KafkaService,
    monkeypatch: pytest.MonkeyPatch,
    async_boundary: AsyncBoundary,
) -> None:
    job, command = new_job()
    ack = KafkaAckableMessage.ack

    async def pause_before_ack(message: KafkaAckableMessage) -> None:
        await async_boundary.pause()
        await ack(message)

    async def exercise() -> None:
        async with kafka_io(b1_kafka) as (producer, admin):
            with monkeypatch.context() as patch:
                patch.setattr(KafkaAckableMessage, "ack", pause_before_ack)
                async with subscriber(b1_kafka, JobWorker(worker_id="before-restart")):
                    await send(producer, command, 0)
                    await async_boundary.wait_until_reached()
                    await db(assert_complete)(job, command)
                    assert await committed(admin, 0) == -1
                assert await committed(admin, 0) == -1

            async with subscriber(b1_kafka, JobWorker(worker_id="after-restart")):
                await eventually(lambda: committed(admin, 0), 1)
                await db(assert_complete)(job, command)
            print(f"POC02 restart message_id={command.message_id} offset=-1->1 attempts=1")

    asyncio.run(exercise())


def test_flow_timeout_records_retry_before_ack_and_preserves_attempt_history(
    postgres: None,
    b1_kafka: KafkaService,
    monkeypatch: pytest.MonkeyPatch,
    async_boundary: AsyncBoundary,
) -> None:
    job, command = new_job()
    execute = flow.execute_diagnostic
    first = True
    ack = KafkaAckableMessage.ack

    async def time_out_once(mode: str, **kwargs: Any) -> flow.FlowOutcome:
        nonlocal first
        if first:
            first = False
            return await execute(mode, **{**kwargs, "timeout_seconds": 0.05, "delay_seconds": 1})
        return await execute(mode, **kwargs)

    async def pause_before_ack(message: KafkaAckableMessage) -> None:
        if message.raw_message.offset == 0:
            await async_boundary.pause()
        await ack(message)

    def verify_retry() -> Outbox:
        job.refresh_from_db()
        assert job.status == Job.Status.RETRYING
        assert job.result is None
        assert inbox(command) == Inbox.Outcome.RETRIED
        assert terminal_events(job) == []
        attempt = JobAttempt.objects.get(job=job)
        step = JobStep.objects.get(job=job)
        assert attempt.status == JobAttempt.Status.FAILED
        assert step.status == JobStep.Status.FAILED
        assert attempt.error_code == step.error_code == "FLOW_STEP_TIMEOUT"
        retry = Outbox.objects.get(message_id=job.active_message_id)
        assert retry.payload["causation_id"] == str(command.message_id)
        assert retry.payload["payload"]["attempt_in_generation"] == 2
        return retry

    monkeypatch.setattr(flow, "execute_diagnostic", time_out_once)
    monkeypatch.setattr(KafkaAckableMessage, "ack", pause_before_ack)

    async def exercise() -> None:
        async with kafka_io(b1_kafka) as (producer, admin), subscriber(b1_kafka, JobWorker()):
            try:
                await send(producer, command, 1)
                await async_boundary.wait_until_reached()
                retry = await db(verify_retry)()
                assert await committed(admin, 1) == -1
            finally:
                async_boundary.release()
            await eventually(lambda: committed(admin, 1), 1)
            await send(producer, retry, 1)
            await eventually(lambda: committed(admin, 1), 2)
            await db(assert_complete)(job, retry, attempts=2)
            assert await db(inbox)(command) == Inbox.Outcome.RETRIED
            print(
                f"POC02 timeout message_id={command.message_id} retry={retry.message_id} offset=2"
            )

    asyncio.run(exercise())


def test_rebalance_and_manual_recovery_fence_late_result(
    postgres: None,
    b1_postgres: str,
    b1_kafka: KafkaService,
    monkeypatch: pytest.MonkeyPatch,
    async_boundary: AsyncBoundary,
) -> None:
    job, command = new_job()
    old_delivery_exited = asyncio.Event()
    replay_started = asyncio.Event()
    replay_ack = asyncio.Event()
    old_client: AIOKafkaConsumer | None = None
    original_ack = KafkaAckableMessage.ack

    class OldWorker(JobWorker):
        async def _run_flow(
            self, mode: str, *, trace_id: str, correlation_id: str
        ) -> dict[str, Any]:
            await async_boundary.pause()
            return await super()._run_flow(mode, trace_id=trace_id, correlation_id=correlation_id)

        async def process_message(
            self, body: dict[str, Any], headers: dict[str, str] | None = None
        ) -> bool | None:
            try:
                return await super().process_message(body, headers)
            finally:
                old_delivery_exited.set()

    class NewWorker(JobWorker):
        async def process_message(
            self, body: dict[str, Any], headers: dict[str, str] | None = None
        ) -> bool | None:
            if body["message_id"] == str(command.message_id):
                replay_started.set()
            return await super().process_message(body, headers)

    async def observe_ack(message: KafkaAckableMessage) -> None:
        if message.consumer is not old_client and message.raw_message.offset == 0:
            replay_ack.set()
        await original_ack(message)

    def recover() -> Outbox:
        job.refresh_from_db()
        assert job.status == Job.Status.INTERRUPTED
        assert job.lease_until is None
        assert job.active_execution_id is None
        attempt = JobAttempt.objects.get(job=job)
        assert attempt.status == JobAttempt.Status.INTERRUPTED
        assert attempt.error_code == "LEASE_EXPIRED"
        assert terminal_events(job)[0]["message_type"] == "SystemDiagnosticInterrupted"
        assert inbox(command) == Inbox.Outcome.IGNORED
        new = retry_diagnostic(job_id=job.id, idempotency_key=uuid4()).job
        assert new.generation == job.generation + 1
        return Outbox.objects.get(message_id=new.active_message_id)

    def snapshot() -> tuple[list[dict], list[dict], list[dict], list[dict[str, object]]]:
        return (
            list(Job.objects.filter(pk=job.pk).values()),
            list(JobAttempt.objects.filter(job=job).order_by("attempt_number").values()),
            list(JobStep.objects.filter(job=job).order_by("attempt_number").values()),
            terminal_events(job),
        )

    monkeypatch.setattr(KafkaAckableMessage, "ack", observe_ack)

    async def exercise() -> None:
        nonlocal old_client
        async with (
            kafka_io(b1_kafka) as (producer, admin),
            subscriber(b1_kafka, OldWorker(worker_id="old-owner")) as first_broker,
        ):
            try:
                await send(producer, command, 2)
                await async_boundary.wait_until_reached()
                # Close real group members while the old application handler remains alive.
                # This forces the next subscriber to take ownership of partition 2.
                (registered,) = first_broker.subscribers
                tp = TopicPartition(TOPIC, 2)
                (old_client,) = [c for c in registered.consumer_subgroup if tp in c.assignment()]
                await asyncio.gather(*(client.stop() for client in registered.consumer_subgroup))
                assert await committed(admin, 2) == -1
                async with subscriber(b1_kafka, NewWorker(worker_id="new-owner")):
                    await asyncio.wait_for(replay_started.wait(), 10)
                    assert not old_delivery_exited.is_set()
                    try:
                        await asyncio.wait_for(replay_ack.wait(), 1)
                    except TimeoutError:
                        pass
                    premature_ack = replay_ack.is_set()
                    live_inbox = await db(inbox)(command)
                    live_offset = await committed(admin, 2)
                    await db(expire_lease)(job)
                    reaper = await asyncio.create_subprocess_exec(
                        sys.executable,
                        "manage.py",
                        "reap_expired_leases",
                        "--watch",
                        env={**os.environ, "DATABASE_URL": b1_postgres},
                    )
                    try:
                        await eventually(
                            db(lambda: Job.objects.get(pk=job.pk).status),
                            Job.Status.INTERRUPTED,
                        )
                        retry = await db(recover)()
                    finally:
                        if reaper.returncode is None:
                            reaper.terminate()
                            await asyncio.wait_for(reaper.wait(), 5)
                    await eventually(lambda: committed(admin, 2), 1)
                    await send(producer, retry, 2)
                    await eventually(lambda: committed(admin, 2), 2)
                    await db(assert_complete)(job, retry, attempts=2)
                    before = await db(snapshot)()
                    assert [row["status"] for row in before[1]] == ["INTERRUPTED", "COMPLETED"]
                    assert [row["status"] for row in before[2]] == ["INTERRUPTED", "COMPLETED"]
                    async_boundary.release()
                    await asyncio.wait_for(old_delivery_exited.wait(), 10)
                    assert await db(snapshot)() == before
                    print(
                        f"POC02 rebalance live_inbox={live_inbox} live_offset={live_offset} "
                        f"final_offset=2 old={command.message_id} recovered={retry.message_id} "
                        "late_result_preserved_snapshot=true"
                    )
                    assert (premature_ack, live_inbox, live_offset) == (False, None, -1)
            finally:
                async_boundary.release()

    asyncio.run(exercise())
