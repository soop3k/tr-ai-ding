"""Characterize subscriber delivery and ACK control against real Kafka."""

import asyncio
import os

from aiokafka import TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from faststream import AckPolicy
from faststream.kafka import KafkaBroker, KafkaMessage
from poc02_harness import check_runtime, new_namespace

TRACEPARENT = "00-0123456789abcdef0123456789abcdef-0123456789abcdef-01"


def test_manual_ack_controls_offsets_while_three_partitions_suspend() -> None:
    runtime = check_runtime(os.environ)
    asyncio.run(_probe_subscriber(runtime.bootstrap_servers))


async def _probe_subscriber(bootstrap_servers: str) -> None:
    namespace = new_namespace()
    partitions = [TopicPartition(namespace.topic, partition) for partition in range(3)]
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap_servers, request_timeout_ms=5000)
    broker = KafkaBroker(
        bootstrap_servers,
        request_timeout_ms=5000,
        graceful_timeout=5,
        logger=None,
    )
    deliveries: asyncio.Queue[tuple[dict[str, int], KafkaMessage]] = asyncio.Queue()
    releases = [asyncio.Event() for _ in partitions]
    completed = [asyncio.Event() for _ in partitions]

    @broker.subscriber(
        namespace.topic,
        group_id=namespace.group,
        ack_policy=AckPolicy.MANUAL,
        auto_offset_reset="earliest",
        max_workers=3,
    )
    async def consume(body: dict[str, int], message: KafkaMessage) -> None:
        record = message.raw_message
        assert not isinstance(record, tuple)
        await deliveries.put((body, message))
        await releases[record.partition].wait()
        if record.partition != 1:
            await message.ack()
        completed[record.partition].set()

    try:
        async with asyncio.timeout(55):
            await admin.start()
            await admin.create_topics([NewTopic(namespace.topic, 3, 1)], timeout_ms=5000)
            async with broker:
                await broker.start()
                for partition in partitions:
                    await broker.publish(
                        {"probe": partition.partition},
                        namespace.topic,
                        partition=partition.partition,
                        key=b"poc02-key",
                        headers={"traceparent": TRACEPARENT, "probe-bytes": b"\xff"},
                        correlation_id=f"poc02-{partition.partition}",
                    )

                received = set()
                for _ in partitions:
                    body, message = await deliveries.get()
                    record = message.raw_message
                    assert not isinstance(record, tuple)
                    assert record.topic == namespace.topic
                    assert record.offset == 0
                    assert record.key == b"poc02-key"
                    assert body == {"probe": record.partition}
                    assert message.correlation_id == f"poc02-{record.partition}"
                    assert message.headers["traceparent"] == TRACEPARENT
                    assert message.raw_headers["probe-bytes"] == b"\xff"
                    received.add(record.partition)

                # All handlers delivered their messages while each remained suspended.
                assert received == {0, 1, 2}
                assert not any(event.is_set() for event in completed)
                assert await _committed_offsets(admin, namespace.group, partitions) == [-1, -1, -1]

                releases[0].set()
                await completed[0].wait()
                assert await _committed_offsets(admin, namespace.group, partitions) == [1, -1, -1]

                releases[1].set()
                releases[2].set()
                await asyncio.gather(completed[1].wait(), completed[2].wait())

            assert await _committed_offsets(admin, namespace.group, partitions) == [1, -1, 1]
    finally:
        await admin.close()


async def _committed_offsets(
    admin: AIOKafkaAdminClient,
    group: str,
    partitions: list[TopicPartition],
) -> list[int]:
    offsets = await admin.list_consumer_group_offsets(group, partitions=partitions)
    return [offsets[partition].offset for partition in partitions]
