"""Run one diagnostic through the HTTP, outbox, FastStream and PostgreSQL runtime."""

from __future__ import annotations

import asyncio
import json
import os
from http.cookiejar import CookieJar
from threading import Thread
from urllib.request import HTTPCookieProcessor, Request, build_opener
from uuid import uuid4
from wsgiref.simple_server import make_server

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from aiokafka import TopicPartition  # noqa: E402
from aiokafka.admin import AIOKafkaAdminClient, NewTopic  # noqa: E402
from asgiref.sync import sync_to_async  # noqa: E402
from faststream.kafka import KafkaBroker  # noqa: E402
from opentelemetry import trace  # noqa: E402

from config.wsgi import application  # noqa: E402
from diagnostics.flow import EXPECTED_CHECKSUM  # noqa: E402
from jobs.models import Inbox, Job, JobAttempt, JobStep, Outbox  # noqa: E402
from jobs.worker import CONSUMER_NAME, JobWorker  # noqa: E402
from messaging.consumer import register_job_consumer  # noqa: E402
from messaging.outbox import OutboxPublisherAdapter  # noqa: E402

TOPIC = "system.commands"
GROUP = "traiding.system.diagnostics.v1"


def submit() -> tuple[Job, Outbox, str]:
    trace_id = uuid4().hex
    with make_server("127.0.0.1", 0, application) as server:
        server_thread = Thread(target=server.serve_forever, daemon=True)
        server_thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}/api/v1/system"
            client = build_opener(HTTPCookieProcessor(CookieJar()))
            with client.open(f"{base_url}/csrf", timeout=5) as response:
                token = json.load(response)["csrf_token"]
            request = Request(
                f"{base_url}/jobs/diagnostic",
                data=b'{"mode":"SUCCESS"}',
                headers={
                    "Content-Type": "application/json",
                    "Idempotency-Key": str(uuid4()),
                    "Authorization": "Bearer poc03-private-value",
                    "X-CSRFToken": token,
                    "traceparent": f"00-{trace_id}-{uuid4().hex[:16]}-01",
                },
            )
            with client.open(request, timeout=5) as response:
                assert response.status == 202
                job_id = json.load(response)["job_id"]
        finally:
            server.shutdown()
            server_thread.join(timeout=5)

    job = Job.objects.get(pk=job_id)
    command = Outbox.objects.get(message_id=job.active_message_id)
    assert command.headers["traceparent"].split("-")[1] == trace_id
    assert command.headers["x-correlation-id"] == str(job.correlation_id)
    return job, command, trace_id


async def run() -> None:
    bootstrap = os.environ["KAFKA_BOOTSTRAP_SERVERS"]
    admin = AIOKafkaAdminClient(bootstrap_servers=bootstrap)
    async with asyncio.timeout(25):
        try:
            await admin.start()
            await admin.create_topics([NewTopic(name, 1, 1) for name in (TOPIC, "system.events")])
            job, command, trace_id = await sync_to_async(submit)()
            broker = KafkaBroker(bootstrap, graceful_timeout=1)
            register_job_consumer(broker, JobWorker())
            partition = TopicPartition(TOPIC, 0)
            async with broker:
                await broker.start()
                assert await OutboxPublisherAdapter(broker).publish_once() == 1
                while True:
                    offsets = await admin.list_consumer_group_offsets(GROUP, partitions=[partition])
                    if partition in offsets and offsets[partition].offset >= 0:
                        assert offsets[partition].offset == 1
                        break
                    await asyncio.sleep(0.1)
        finally:
            await admin.close()

    await sync_to_async(job.refresh_from_db)()
    await sync_to_async(command.refresh_from_db)()
    assert command.published_at is not None
    assert job.status == Job.Status.COMPLETED
    assert job.result == {"check": "SHA256", "checksum": EXPECTED_CHECKSUM}
    assert (
        await Inbox.objects.aget(message_id=command.message_id, consumer_name=CONSUMER_NAME)
    ).outcome == Inbox.Outcome.COMPLETED
    assert (await JobAttempt.objects.aget(job=job)).trace_id == trace_id
    assert (await JobStep.objects.aget(job=job)).trace_id == trace_id
    assert await Outbox.objects.filter(message_key=str(job.pk), topic="system.events").acount() == 1
    trace.get_tracer_provider().force_flush()
    print(f"POC03_RESULT {json.dumps({'trace_id': trace_id, 'offset': 1, 'status': job.status})}")


if __name__ == "__main__":
    asyncio.run(run())
