from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractContextManager, ExitStack, asynccontextmanager
from typing import Any

import psycopg
import pytest
from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.structs import ConsumerRecord
from testcontainers.core.container import DockerContainer
from tests.b1 import conftest as b1_fixtures

pytestmark = pytest.mark.integration
b1_kafka = b1_fixtures.b1_kafka
b1_postgres = b1_fixtures.b1_postgres
interrupt_service = b1_fixtures.interrupt_service
TOPIC = "system.commands"

# Run the production command in a separate process. The checkpoints control
# when the real producer queues its send and when the real store marks the row.
CONTROLLED_PUBLISHER = r"""
import asyncio
import sys
from typing import Any

import django

django.setup()

from aiokafka import AIOKafkaProducer
from aiokafka.structs import RecordMetadata
from django.core.management import call_command
from messaging import outbox


async def pause_at(label: str) -> None:
    print(label, flush=True)
    if await asyncio.to_thread(sys.stdin.readline) != "continue\n":
        raise RuntimeError(f"Lost controller at {label}")


original_send = AIOKafkaProducer.send


async def checkpoint_send(
    self: AIOKafkaProducer, topic: str, *args: Any, **kwargs: Any
) -> asyncio.Future[RecordMetadata]:
    # Fetch metadata while Kafka is available so the interrupted send reaches
    # the delivery future even though the broker cannot respond.
    await self.partitions_for(topic)
    await pause_at("READY_TO_SEND")
    delivery = await original_send(self, topic, *args, **kwargs)
    assert not delivery.done()
    print("QUEUED", flush=True)
    return delivery


class CheckpointStore(outbox.DjangoOutboxStore):
    async def mark_published(self, message_id: str) -> None:
        await pause_at("BEFORE_MARK")
        await super().mark_published(message_id)


AIOKafkaProducer.send = checkpoint_send
outbox.DjangoOutboxStore = CheckpointStore
call_command("publish_job_outbox", once=True)
"""


@asynccontextmanager
async def publisher_at_checkpoints(
    env: dict[str, str],
) -> AsyncIterator[asyncio.subprocess.Process]:
    child = await asyncio.create_subprocess_exec(
        sys.executable,
        "-c",
        CONTROLLED_PUBLISHER,
        env=env,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
    )
    try:
        yield child
    finally:
        if child.returncode is None:
            child.kill()
        await asyncio.wait_for(child.wait(), timeout=10)


async def expect_checkpoint(
    child: asyncio.subprocess.Process, expected: bytes, *, timeout: float = 10
) -> None:
    assert child.stdout is not None
    line = await asyncio.wait_for(child.stdout.readline(), timeout=timeout)
    assert line == expected + b"\n"


@asynccontextmanager
async def kafka_reader(
    bootstrap_servers: str,
) -> AsyncIterator[tuple[AIOKafkaConsumer, TopicPartition]]:
    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap_servers,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        group_id=None,
    )
    partition = TopicPartition(TOPIC, 0)
    consumer.assign([partition])
    try:
        await asyncio.wait_for(consumer.start(), timeout=15)
        yield consumer, partition
    finally:
        await asyncio.wait_for(consumer.stop(), timeout=10)


async def topic_end_offset(bootstrap_servers: str) -> int:
    consumer = AIOKafkaConsumer(
        bootstrap_servers=bootstrap_servers,
        enable_auto_commit=False,
        group_id=None,
    )
    partition = TopicPartition(TOPIC, 0)
    consumer.assign([partition])
    try:
        await asyncio.wait_for(consumer.start(), timeout=15)
        return (await consumer.end_offsets([partition]))[partition]
    finally:
        await asyncio.wait_for(consumer.stop(), timeout=10)


def assert_delivery(
    record: ConsumerRecord, *, key: str, payload: dict[str, Any], headers: dict[str, str]
) -> None:
    assert record.key == key.encode("utf-8")
    assert json.loads(record.value) == payload
    for name, value in headers.items():
        assert [actual for header, actual in record.headers if header == name] == [
            value.encode("utf-8")
        ]


@pytest.mark.parametrize("crash_before_ack", [True, False], ids=["before-ack", "after-ack"])
def test_publisher_replays_committed_row_after_process_death(
    b1_postgres: str,
    b1_kafka: b1_fixtures.KafkaService,
    interrupt_service: Callable[[DockerContainer], AbstractContextManager[None]],
    crash_before_ack: bool,
) -> None:
    env = {
        **os.environ,
        "DATABASE_URL": b1_postgres,
        "DJANGO_SETTINGS_MODULE": "config.settings",
        "KAFKA_BOOTSTRAP_SERVERS": b1_kafka.bootstrap_servers,
    }
    # Commit through the real acceptance transaction. Inspect durability from
    # a separate PostgreSQL connection.
    subprocess.run(
        [
            sys.executable,
            "manage.py",
            "shell",
            "--command",
            "from jobs.application import accept_diagnostic; "
            "from uuid import uuid4; accept_diagnostic(mode='SUCCESS', idempotency_key=uuid4())",
        ],
        env=env,
        check=True,
        timeout=15,
    )

    async def restart_publisher() -> None:
        process = await asyncio.create_subprocess_exec(
            sys.executable, "manage.py", "publish_job_outbox", "--once", env=env
        )
        try:
            assert await asyncio.wait_for(process.wait(), timeout=25) == 0
        finally:
            if process.returncode is None:
                process.kill()
                await asyncio.wait_for(process.wait(), timeout=10)

    with psycopg.connect(b1_postgres, connect_timeout=3, autocommit=True) as db:
        row = db.execute(
            "SELECT message_id, message_key, payload, headers FROM messaging_outbox"
        ).fetchone()
        assert row is not None
        message_id, key, payload, headers = row
        assert payload["message_id"] == str(message_id)
        assert headers["x-correlation-id"] == payload["correlation_id"]
        assert headers["traceparent"].startswith("00-")

        def publication() -> tuple[bool, int, bool | None]:
            state = db.execute(
                "SELECT published_at IS NOT NULL, attempts, lease_until > now() "
                "FROM messaging_outbox WHERE message_id = %s",
                (message_id,),
            ).fetchone()
            assert state is not None
            return state

        async def exercise() -> None:
            assert publication() == (False, 0, None)
            await b1_kafka.create_topic(TOPIC)
            # Keep Kafka paused through SIGKILL so an acknowledgement cannot
            # complete between the database assertion and the process exit.
            with ExitStack() as broker:
                async with publisher_at_checkpoints(env) as child:
                    await expect_checkpoint(child, b"READY_TO_SEND")
                    assert publication() == (False, 1, True)
                    if crash_before_ack:
                        broker.enter_context(interrupt_service(b1_kafka.container))

                    assert child.stdin is not None
                    child.stdin.write(b"continue\n")
                    await child.stdin.drain()
                    await expect_checkpoint(child, b"QUEUED")

                    if crash_before_ack:
                        with pytest.raises(TimeoutError):
                            await expect_checkpoint(child, b"BEFORE_MARK", timeout=1)
                    else:
                        await expect_checkpoint(child, b"BEFORE_MARK")
                        async with kafka_reader(b1_kafka.bootstrap_servers) as (reader, _):
                            original = await asyncio.wait_for(reader.getone(), timeout=10)
                            assert original.offset == 0
                            assert_delivery(original, key=key, payload=payload, headers=headers)

                    assert publication() == (False, 1, True)
                assert child.returncode == -signal.SIGKILL

            assert publication() == (False, 1, True)
            await restart_publisher()
            assert publication() == (False, 1, True)

            offset_before_replay = await topic_end_offset(b1_kafka.bootstrap_servers)

            # Move the abandoned lease into the past without a wall-clock sleep.
            db.execute(
                "UPDATE messaging_outbox SET lease_until = now() - interval '1 second' "
                "WHERE message_id = %s",
                (message_id,),
            )
            await restart_publisher()
            assert publication() == (True, 2, None)
            offset_after_replay = await topic_end_offset(b1_kafka.bootstrap_servers)
            assert offset_after_replay == offset_before_replay + 1

            await restart_publisher()
            assert publication() == (True, 2, None)
            assert await topic_end_offset(b1_kafka.bootstrap_servers) == offset_after_replay
            async with kafka_reader(b1_kafka.bootstrap_servers) as (reader, partition):
                log_size = (await reader.end_offsets([partition]))[partition]
                # Kafka may process a buffered request after it resumes, even
                # though the dead producer never received its acknowledgement.
                assert log_size in ({1, 2} if crash_before_ack else {2})
                for offset in range(log_size):
                    delivery = await asyncio.wait_for(reader.getone(), timeout=10)
                    assert delivery.offset == offset
                    assert_delivery(delivery, key=key, payload=payload, headers=headers)

            print(
                f"POC01 phase={'before-ack' if crash_before_ack else 'after-ack'} "
                f"publisher_exit={child.returncode} kafka_records={log_size} "
                f"attempts=2 published=true "
                f"traceparent={headers['traceparent']} message_id={message_id}"
            )

        asyncio.run(exercise())
