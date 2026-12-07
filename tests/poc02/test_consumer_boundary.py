"""Prove the test-only consumer boundary against real Kafka and PostgreSQL."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass, field

import psycopg
from aiokafka import TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from faststream import AckPolicy
from faststream.kafka import KafkaBroker, KafkaMessage
from inbox_adapter import InboxAdapter
from poc02_harness import check_runtime, new_namespace
from psycopg import Connection, sql
from psycopg.pq import TransactionStatus


@dataclass
class AckRecorder:
    """Record observer visibility immediately before invoking FastStream ACK."""

    observer: Connection
    schema: str
    events: list[tuple[str, str]] = field(default_factory=list)
    acknowledged: list[str] = field(default_factory=list)
    visibility: dict[str, tuple[int, int]] = field(default_factory=dict)

    def _counts(self, message_id: str) -> tuple[int, int]:
        row = self.observer.execute(
            sql.SQL(
                """SELECT
                    (SELECT count(*) FROM {}.inbox WHERE message_id = %s),
                    (SELECT count(*) FROM {}.effects WHERE inbox_message_id = %s)
                """
            ).format(sql.Identifier(self.schema), sql.Identifier(self.schema)),
            (message_id, message_id),
        ).fetchone()
        return row

    async def ack(self, message: KafkaMessage, message_id: str) -> None:
        self.visibility[message_id] = self._counts(message_id)
        self.events.append(("visible", message_id))
        await message.ack()
        self.acknowledged.append(message_id)
        self.events.append(("ack", message_id))


def test_consumer_boundary_commits_inbox_before_ack_and_not_after_rollback() -> None:
    """A real three-partition delivery suspends only after DB commit/rollback."""
    runtime = check_runtime(os.environ)
    asyncio.run(
        _probe_consumer_boundary(runtime.bootstrap_servers, os.environ["POC02_DATABASE_URL"])
    )


async def _probe_consumer_boundary(bootstrap_servers: str, database_url: str) -> None:
    namespace = new_namespace()
    partitions = [TopicPartition(namespace.topic, partition) for partition in range(3)]
    handler_connection = psycopg.connect(database_url, connect_timeout=5)
    observer_connection = psycopg.connect(database_url, connect_timeout=5)
    adapter = InboxAdapter(handler_connection, namespace.schema)
    adapter.create_schema()
    recorder = AckRecorder(observer_connection, namespace.schema)
    broker = KafkaBroker(
        bootstrap_servers,
        request_timeout_ms=5000,
        graceful_timeout=5,
        logger=None,
    )
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=5000)
    delivered: asyncio.Queue[tuple[int, str]] = asyncio.Queue()
    suspend = asyncio.Event()
    transaction_statuses: dict[str, TransactionStatus] = {}

    @broker.subscriber(
        namespace.topic,
        group_id=namespace.group,
        ack_policy=AckPolicy.MANUAL,
        auto_offset_reset="earliest",
        max_workers=3,
    )
    async def consume(body: dict[str, str], message: KafkaMessage) -> None:
        record = message.raw_message
        assert not isinstance(record, tuple)
        message_id = body["message_id"]

        if message_id == "rollback-message":
            try:
                with adapter.transaction() as transaction:
                    transaction._apply(
                        message_id,
                        "boundary-consumer",
                        "job-completed",
                        {"message_id": message_id},
                    )
                    raise RuntimeError("rollback before ACK")
            except RuntimeError as error:
                assert str(error) == "rollback before ACK"
            transaction_statuses[message_id] = handler_connection.info.transaction_status
        else:
            assert adapter.apply(
                message_id,
                "boundary-consumer",
                "job-completed",
                {"message_id": message_id},
            )
            transaction_statuses[message_id] = handler_connection.info.transaction_status

        await delivered.put((record.partition, message_id))
        await suspend.wait()
        if message_id != "rollback-message":
            await recorder.ack(message, message_id)

    try:
        async with asyncio.timeout(55):
            await admin.start()
            await admin.create_topics([NewTopic(namespace.topic, 3, 1)], timeout_ms=5000)
            async with broker:
                await broker.start()
                for partition, message_id in enumerate(
                    ("committed-message-0", "rollback-message", "committed-message-2")
                ):
                    await broker.publish(
                        {"message_id": message_id},
                        namespace.topic,
                        partition=partition,
                        correlation_id=f"boundary-{partition}",
                    )

                received = {await delivered.get() for _ in partitions}
                assert received == {
                    (0, "committed-message-0"),
                    (1, "rollback-message"),
                    (2, "committed-message-2"),
                }
                assert transaction_statuses == {
                    "committed-message-0": TransactionStatus.IDLE,
                    "rollback-message": TransactionStatus.IDLE,
                    "committed-message-2": TransactionStatus.IDLE,
                }
                assert recorder.acknowledged == []
                assert recorder.visibility == {}
                assert _count_for(
                    observer_connection, namespace.schema, "committed-message-0"
                ) == (1, 1)
                assert _count_for(
                    observer_connection, namespace.schema, "committed-message-2"
                ) == (1, 1)
                assert _count_for(observer_connection, namespace.schema, "rollback-message") == (
                    0,
                    0,
                )
                assert await _committed_offsets(admin, namespace.group, partitions) == [-1, -1, -1]

                suspend.set()
                await asyncio.sleep(0)
                for message_id in ("committed-message-0", "committed-message-2"):
                    while message_id not in recorder.acknowledged:
                        await asyncio.sleep(0)

            assert recorder.visibility == {
                "committed-message-0": (1, 1),
                "committed-message-2": (1, 1),
            }
            assert set(recorder.acknowledged) == {
                "committed-message-0",
                "committed-message-2",
            }
            assert set(recorder.events) == {
                ("visible", "committed-message-0"),
                ("ack", "committed-message-0"),
                ("visible", "committed-message-2"),
                ("ack", "committed-message-2"),
            }
            for message_id in ("committed-message-0", "committed-message-2"):
                visible = recorder.events.index(("visible", message_id))
                acknowledged = recorder.events.index(("ack", message_id))
                assert visible < acknowledged
            assert await _committed_offsets(admin, namespace.group, partitions) == [1, -1, 1]
            assert _count_for(observer_connection, namespace.schema, "rollback-message") == (0, 0)
    finally:
        await admin.close()
        observer_connection.rollback()
        handler_connection.rollback()
        with handler_connection.transaction():
            handler_connection.execute(
                sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(namespace.schema))
            )
        observer_connection.close()
        handler_connection.close()


def _count_for(connection: Connection, schema: str, message_id: str) -> tuple[int, int]:
    row = connection.execute(
        sql.SQL(
            """SELECT
                (SELECT count(*) FROM {}.inbox WHERE message_id = %s),
                (SELECT count(*) FROM {}.effects WHERE inbox_message_id = %s)
            """
        ).format(sql.Identifier(schema), sql.Identifier(schema)),
        (message_id, message_id),
    ).fetchone()
    return row


async def _committed_offsets(
    admin: AIOKafkaAdminClient,
    group: str,
    partitions: list[TopicPartition],
) -> list[int]:
    offsets = await admin.list_consumer_group_offsets(group, partitions=partitions)
    return [offsets[partition].offset for partition in partitions]
