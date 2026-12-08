from __future__ import annotations

import asyncio
from urllib.request import urlopen

import psycopg
import pytest
from aiokafka.admin import AIOKafkaAdminClient


@pytest.mark.unit
def test_async_boundary_can_release_paused_work(async_boundary):
    async def exercise():
        work = asyncio.create_task(async_boundary.pause())
        await async_boundary.wait_until_reached()
        assert not work.done()
        async_boundary.release()
        await asyncio.wait_for(work, timeout=1)

    asyncio.run(exercise())


@pytest.mark.unit
def test_thread_boundary_can_release_paused_work(thread_boundary):
    async def exercise():
        work = asyncio.create_task(asyncio.to_thread(thread_boundary.pause))
        await asyncio.to_thread(thread_boundary.wait_until_reached)
        assert not work.done()
        thread_boundary.release()
        await asyncio.wait_for(work, timeout=1)

    asyncio.run(exercise())


@pytest.mark.integration
def test_b1_postgres_is_migrated(b1_postgres):
    with psycopg.connect(b1_postgres, connect_timeout=3) as connection:
        assert connection.execute("SELECT to_regclass('jobs_job')").fetchone() == ("jobs_job",)


@pytest.mark.integration
def test_b1_kafka_provisions_partitioned_topics(b1_kafka):
    async def describe_partition_count():
        await b1_kafka.create_topic("system.commands", partitions=3)
        admin = AIOKafkaAdminClient(bootstrap_servers=b1_kafka.bootstrap_servers)
        async with asyncio.timeout(10):
            try:
                await admin.start()
                topics = await admin.describe_topics(["system.commands"])
                return len(topics[0]["partitions"])
            finally:
                await admin.close()

    assert asyncio.run(describe_partition_count()) == 3


@pytest.mark.integration
def test_b1_service_interruption_restores_jaeger_on_the_same_endpoint(interrupt_service, b1_jaeger):
    url = f"{b1_jaeger.query_url}/api/services"
    with interrupt_service(b1_jaeger.container):
        with pytest.raises(TimeoutError):
            urlopen(url, timeout=0.5).close()

    with urlopen(url, timeout=3) as response:
        assert response.status == 200


@pytest.mark.integration
def test_b1_loki_serves_the_query_api(b1_loki):
    with urlopen(f"{b1_loki.url}/loki/api/v1/labels", timeout=3) as response:
        assert response.status == 200
