"""Real Kafka/PostgreSQL probes for P02.4 recovery semantics."""

from __future__ import annotations

import asyncio
import os
import time

import psycopg
from aiokafka import TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from faststream import AckPolicy
from faststream.kafka import KafkaBroker, KafkaMessage
from inbox_adapter import InboxAdapter, SanitizedDisposition
from poc02_harness import check_runtime, new_namespace
from psycopg import sql

_CONSUMER = "recovery-consumer"


def test_restart_redelivery_has_one_durable_effect() -> None:
    """An unacknowledged first delivery is redelivered after restart and deduped."""
    runtime = check_runtime(os.environ)
    asyncio.run(
        _probe_restart_redelivery(runtime.bootstrap_servers, os.environ["POC02_DATABASE_URL"])
    )


def test_stale_generation_and_terminal_job_are_no_ops() -> None:
    """A stale recovery command and a terminal job cannot create a second effect."""
    runtime = check_runtime(os.environ)
    asyncio.run(
        _probe_recovery_fencing(runtime.bootstrap_servers, os.environ["POC02_DATABASE_URL"])
    )


def test_transient_failure_retries_immediately_with_bounded_timeout() -> None:
    """A transient handler failure gets one immediate retry, with no delay field."""
    runtime = check_runtime(os.environ)
    asyncio.run(
        _probe_transient_retry(runtime.bootstrap_servers, os.environ["POC02_DATABASE_URL"])
    )


def test_invalid_envelope_is_disposed_without_an_effect() -> None:
    """An invalid envelope is durably disposed and never enters the effect table."""
    runtime = check_runtime(os.environ)
    asyncio.run(
        _probe_invalid_envelope(runtime.bootstrap_servers, os.environ["POC02_DATABASE_URL"])
    )


async def _probe_restart_redelivery(bootstrap_servers: str, database_url: str) -> None:
    namespace = new_namespace()
    connection = psycopg.connect(database_url, connect_timeout=5)
    adapter = InboxAdapter(connection, namespace.schema)
    adapter.create_schema()
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=5000)
    first_seen = asyncio.Event()
    second_seen = asyncio.Event()
    deliveries: list[int] = []
    try:
        await admin.start()
        await admin.create_topics([NewTopic(namespace.topic, 1, 1)], timeout_ms=5000)

        first = KafkaBroker(
            bootstrap_servers, request_timeout_ms=5000, graceful_timeout=5, logger=None
        )

        @first.subscriber(
            namespace.topic,
            group_id=namespace.group,
            ack_policy=AckPolicy.MANUAL,
            auto_offset_reset="earliest",
        )
        async def first_consumer(body: dict[str, str], message: KafkaMessage) -> None:
            record = message.raw_message
            assert not isinstance(record, tuple)
            deliveries.append(record.offset)
            assert adapter.apply(body["message_id"], _CONSUMER, "job-completed", body)
            first_seen.set()
            # Simulate a worker restart after the DB commit and before ACK.

        async with first:
            await first.start()
            await first.publish({"message_id": "restart-message"}, namespace.topic)
            await asyncio.wait_for(first_seen.wait(), timeout=10)

        second = KafkaBroker(
            bootstrap_servers, request_timeout_ms=5000, graceful_timeout=5, logger=None
        )

        @second.subscriber(
            namespace.topic,
            group_id=namespace.group,
            ack_policy=AckPolicy.MANUAL,
            auto_offset_reset="earliest",
        )
        async def second_consumer(body: dict[str, str], message: KafkaMessage) -> None:
            record = message.raw_message
            assert not isinstance(record, tuple)
            deliveries.append(record.offset)
            assert adapter.apply(body["message_id"], _CONSUMER, "job-completed", body) is False
            await message.ack()
            second_seen.set()

        async with second:
            await second.start()
            await asyncio.wait_for(second_seen.wait(), timeout=15)

        assert deliveries == [0, 0]
        assert adapter.count("inbox") == 1
        assert adapter.count("effects") == 1
        assert await _committed_offset(admin, namespace.group, namespace.topic) == 1
    finally:
        await admin.close()
        connection.rollback()
        with connection.transaction():
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace.schema))
            )
        connection.close()


async def _probe_recovery_fencing(bootstrap_servers: str, database_url: str) -> None:
    del bootstrap_servers  # This probe intentionally uses the shared adapter transaction.
    namespace = new_namespace()
    connection = psycopg.connect(database_url, connect_timeout=5)
    adapter = InboxAdapter(connection, namespace.schema)
    adapter.create_schema()
    try:
        with adapter.transaction():
            connection.execute(
                sql.SQL(
                    """CREATE TABLE {}.jobs (
                        job_id text PRIMARY KEY,
                        generation integer NOT NULL,
                        status text NOT NULL CHECK (status IN ('RUNNING', 'SUCCEEDED', 'FAILED'))
                    )"""
                ).format(sql.Identifier(namespace.schema))
            )
            connection.execute(
                sql.SQL("INSERT INTO {}.jobs VALUES (%s, %s, %s)").format(
                    sql.Identifier(namespace.schema)
                ),
                ("job-1", 2, "SUCCEEDED"),
            )

        # A stale generation and a terminal job are both durable no-ops.
        assert _recovery_allowed(connection, namespace.schema, "job-1", 1) is False
        with adapter.transaction():
            adapter.insert_outcome(
                "stale-recovery-message", _CONSUMER, "IGNORED", "stale generation"
            )
        assert _recovery_allowed(connection, namespace.schema, "job-1", 2) is False
        with adapter.transaction():
            adapter.insert_outcome(
                "terminal-recovery-message", _CONSUMER, "IGNORED", "terminal job"
            )
        assert adapter.count("inbox") == 2
        assert adapter.count("effects") == 0
        assert adapter.outcomes() == [
            ("stale-recovery-message", _CONSUMER, "IGNORED"),
            ("terminal-recovery-message", _CONSUMER, "IGNORED"),
        ]

        with adapter.transaction():
            connection.execute(
                sql.SQL("UPDATE {}.jobs SET status = 'RUNNING' WHERE job_id = %s").format(
                    sql.Identifier(namespace.schema)
                ),
                ("job-1",),
            )
        assert _recovery_allowed(connection, namespace.schema, "job-1", 2) is True
        assert adapter.apply("recovery-message", _CONSUMER, "job-completed", {"job_id": "job-1"})
        with adapter.transaction():
            connection.execute(
                sql.SQL("UPDATE {}.jobs SET status = 'SUCCEEDED' WHERE job_id = %s").format(
                    sql.Identifier(namespace.schema)
                ),
                ("job-1",),
            )
        assert adapter.count("inbox") == 3
        assert adapter.count("effects") == 1
        assert adapter.outcomes() == [
            ("recovery-message", _CONSUMER, "APPLIED"),
            ("stale-recovery-message", _CONSUMER, "IGNORED"),
            ("terminal-recovery-message", _CONSUMER, "IGNORED"),
        ]
    finally:
        connection.rollback()
        with connection.transaction():
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace.schema))
            )
        connection.close()


async def _probe_transient_retry(bootstrap_servers: str, database_url: str) -> None:
    namespace = new_namespace()
    connection = psycopg.connect(database_url, connect_timeout=5)
    adapter = InboxAdapter(connection, namespace.schema)
    adapter.create_schema()
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=5000)
    attempts = 0
    delivery_times: list[float] = []
    first_failure = asyncio.Event()
    offset_checked = asyncio.Event()
    completed = asyncio.Event()
    try:
        await admin.start()
        await admin.create_topics([NewTopic(namespace.topic, 1, 1)], timeout_ms=5000)
        broker = KafkaBroker(
            bootstrap_servers,
            request_timeout_ms=5000,
            graceful_timeout=5,
            logger=None,
        )

        @broker.subscriber(
            namespace.topic,
            group_id=namespace.group,
            ack_policy=AckPolicy.NACK_ON_ERROR,
            auto_offset_reset="earliest",
            consumer_timeout_ms=100,
            max_poll_interval_ms=5000,
        )
        async def consume(body: dict[str, str], message: KafkaMessage) -> None:
            nonlocal attempts
            attempts += 1
            delivery_times.append(time.monotonic())
            if attempts == 1:
                try:
                    async with asyncio.timeout(0.1):
                        await asyncio.sleep(1)
                except TimeoutError:
                    first_failure.set()
                    await offset_checked.wait()
                    raise
            assert adapter.apply(body["message_id"], _CONSUMER, "job-completed", body)
            await message.ack()
            completed.set()

        async with asyncio.timeout(25):
            async with broker:
                await broker.start()
                await broker.publish({"message_id": "transient-message"}, namespace.topic)
                await first_failure.wait()
                assert await _committed_offset(admin, namespace.group, namespace.topic) == -1
                offset_checked.set()
                await completed.wait()

        assert attempts == 2
        assert delivery_times[1] - delivery_times[0] < 5
        assert adapter.columns()["inbox"].isdisjoint({"available_at", "retry_at"})
        assert adapter.count("inbox") == 1
        assert adapter.count("effects") == 1
        assert await _committed_offset(admin, namespace.group, namespace.topic) == 1
    finally:
        await admin.close()
        connection.rollback()
        with connection.transaction():
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace.schema))
            )
        connection.close()


async def _probe_invalid_envelope(bootstrap_servers: str, database_url: str) -> None:
    namespace = new_namespace()
    connection = psycopg.connect(database_url, connect_timeout=5)
    adapter = InboxAdapter(connection, namespace.schema)
    adapter.create_schema()
    observer = psycopg.connect(database_url, connect_timeout=5)
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=5000)
    completed = asyncio.Event()
    try:
        await admin.start()
        await admin.create_topics([NewTopic(namespace.topic, 1, 1)], timeout_ms=5000)
        broker = KafkaBroker(
            bootstrap_servers, request_timeout_ms=5000, graceful_timeout=5, logger=None
        )

        @broker.subscriber(
            namespace.topic,
            group_id=namespace.group,
            ack_policy=AckPolicy.MANUAL,
            auto_offset_reset="earliest",
        )
        async def consume(body: dict[str, str], message: KafkaMessage) -> None:
            assert body == {"payload": "invalid"}
            record = message.raw_message
            assert not isinstance(record, tuple)
            message_id = "invalid-envelope-" + str(record.offset)
            adapter.record_disposition(
                message_id,
                _CONSUMER,
                SanitizedDisposition.from_invalid_message(
                    record.topic,
                    record.partition,
                    record.offset,
                    "missing message_id in envelope secret=hidden",
                ),
            )
            assert observer.execute(
                sql.SQL(
                    "SELECT outcome FROM {}.inbox WHERE message_id = %s AND consumer_name = %s"
                ).format(sql.Identifier(namespace.schema)),
                (message_id, _CONSUMER),
            ).fetchone() == ("DISPOSED",)
            await message.ack()
            completed.set()

        async with broker:
            await broker.start()
            await broker.publish({"payload": "invalid"}, namespace.topic)
            await asyncio.wait_for(completed.wait(), timeout=10)

        assert adapter.count("inbox") == 1
        assert adapter.count("effects") == 0
        assert adapter.outcomes() == [("invalid-envelope-0", _CONSUMER, "DISPOSED")]
        assert adapter.disposition("invalid-envelope-0", _CONSUMER)[3] == (
            "missing message_id in envelope"
        )
        assert await _committed_offset(admin, namespace.group, namespace.topic) == 1
    finally:
        await admin.close()
        observer.rollback()
        observer.close()
        connection.rollback()
        with connection.transaction():
            connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace.schema))
            )
        connection.close()


def _recovery_allowed(
    connection: psycopg.Connection, schema: str, job_id: str, generation: int
) -> bool:
    row = connection.execute(
        sql.SQL("SELECT generation, status FROM {}.jobs WHERE job_id = %s").format(
            sql.Identifier(schema)
        ),
        (job_id,),
    ).fetchone()
    return row is not None and row[0] == generation and row[1] == "RUNNING"


async def _committed_offset(admin: AIOKafkaAdminClient, group: str, topic: str) -> int:
    offsets = await admin.list_consumer_group_offsets(group, partitions=[TopicPartition(topic, 0)])
    return offsets[TopicPartition(topic, 0)].offset
