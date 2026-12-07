"""Live POC03 acceptance probes for Kafka, PostgreSQL, and Jaeger OTLP."""

from __future__ import annotations

import asyncio
import json
import os
import time
from dataclasses import dataclass, field
from uuid import uuid4

import requests
from aiokafka import TopicPartition
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from faststream import AckPolicy
from faststream.kafka import KafkaBroker, KafkaMessage
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from psycopg import connect
from psycopg import Connection, sql
from psycopg.pq import TransactionStatus

from poc03_harness import EffectStore, Namespace, Runtime, check_runtime, new_namespace
from telemetry.propagation import context_from_headers, extract_context, inject_context


def _trace_provider(
    endpoint: str, *, exporter_timeout: int | None = None
) -> tuple[TracerProvider, trace.Tracer]:
    provider = TracerProvider()
    provider.add_span_processor(
        SimpleSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=exporter_timeout))
    )
    return provider, provider.get_tracer("poc03")


def _query_trace(endpoint: str, trace_id: str) -> dict:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        response = requests.get(f"{endpoint}/api/traces/{trace_id}", timeout=3)
        if response.status_code == 200:
            data = response.json()
            if data.get("data"):
                return data
        time.sleep(0.5)
    raise AssertionError(f"Jaeger did not index trace {trace_id}")


def _wait_for_jaeger(endpoint: str) -> None:
    """Wait for Jaeger's query API before sending OTLP spans."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            response = requests.get(f"{endpoint}/api/services", timeout=2)
        except requests.RequestException:
            response = None
        if response is not None and response.status_code == 200:
            return
        time.sleep(0.5)
    raise AssertionError("Jaeger query API did not become ready")


@dataclass
class AckEvidence:
    """Record Outbox/Inbox/effect visibility immediately before Kafka ACK."""

    observer: Connection[object]
    schema: str
    events: list[str] = field(default_factory=list)
    visibility: tuple[int, int, int] | None = None
    ack_elapsed: float | None = None
    started: float = field(default_factory=time.monotonic)

    def snapshot(self) -> tuple[int, int, int]:
        return tuple(
            int(
                self.observer.execute(
                    sql.SQL("SELECT count(*) FROM {}.{}").format(
                        sql.Identifier(self.schema), sql.Identifier(table)
                    )
                ).fetchone()[0]
            )
            for table in ("outbox", "inbox", "effects")
        )

    async def ack(self, message: KafkaMessage) -> None:
        self.visibility = self.snapshot()
        self.events.append("outbox-inbox-effect-visible")
        # The observer SELECT opens an implicit transaction; close it before
        # awaiting broker ACK so the evidence path mirrors the real boundary.
        self.observer.rollback()
        await message.ack()
        self.ack_elapsed = time.monotonic() - self.started
        self.events.append("ack")


async def _run_faststream_probe(
    runtime: Runtime,
    namespace: Namespace,
    tracer: trace.Tracer,
    *,
    span_prefix: str,
    effect_message_id: str,
) -> tuple[str, str, int, int, AckEvidence]:
    """Publish through Kafka and process with the approved FastStream ACK seam."""
    admin = AIOKafkaAdminClient(bootstrap_servers=runtime.kafka_bootstrap)
    broker = KafkaBroker(
        runtime.kafka_bootstrap,
        request_timeout_ms=5000,
        graceful_timeout=5,
        logger=None,
    )
    delivered: asyncio.Queue[tuple[str, str, int, int]] = asyncio.Queue()
    ingress_connection = connect(
        runtime.database_url, password=runtime.database_password
    )
    ingress_store = EffectStore(ingress_connection, namespace.schema)
    ingress_store.create()
    observer = connect(runtime.database_url, password=runtime.database_password)
    evidence = AckEvidence(observer, namespace.schema)
    trace_id = ""
    correlation_id = ""

    @broker.subscriber(
        namespace.topic,
        group_id=namespace.group,
        ack_policy=AckPolicy.MANUAL,
        auto_offset_reset="earliest",
        max_workers=1,
    )
    async def consume(_body: dict[str, str], message: KafkaMessage) -> None:
        record = message.raw_message
        assert not isinstance(record, tuple)
        received = dict(message.headers)
        assert extract_context(received)[1] == correlation_id
        with tracer.start_as_current_span(
            f"{span_prefix}.consume", context=context_from_headers(received)
        ):
            with connect(
                runtime.database_url, password=runtime.database_password
            ) as connection:
                store = EffectStore(connection, namespace.schema)
                with tracer.start_as_current_span(f"{span_prefix}.effect"):
                    store.apply(effect_message_id, trace_id, correlation_id)
                assert store.count() == 1
        await evidence.ack(message)
        await delivered.put((trace_id, correlation_id, record.offset, record.partition))

    try:
        await admin.start()
        await admin.create_topics(
            [NewTopic(namespace.topic, num_partitions=1, replication_factor=1)]
        )
        async with broker:
            await broker.start()
            with tracer.start_as_current_span(f"{span_prefix}.ingress") as ingress_span:
                trace_id = f"{ingress_span.get_span_context().trace_id:032x}"
                correlation_id = f"corr-{uuid4().hex}"
                headers: dict[str, str] = {}
                inject_context(
                    headers,
                    traceparent=(
                        f"00-{trace_id}-{ingress_span.get_span_context().span_id:016x}-01"
                    ),
                    correlation_id=correlation_id,
                )
                ingress_store.enqueue(
                    effect_message_id,
                    trace_id,
                    correlation_id,
                    headers,
                    {"effect": "effect", "message_id": effect_message_id},
                )
                with tracer.start_as_current_span(f"{span_prefix}.publish"):
                    outbox_headers, outbox_payload, outbox_status = ingress_store.outbox(
                        effect_message_id
                    )
                    assert outbox_status == "PENDING"
                    # Do not hold the read transaction across the broker await.
                    assert ingress_connection.info.transaction_status == TransactionStatus.IDLE
                    await broker.publish(
                        outbox_payload,
                        namespace.topic,
                        key=b"poc03",
                        headers=outbox_headers,
                    )
                    ingress_store.mark_published(effect_message_id)
                    assert ingress_store.outbox(effect_message_id)[2] == "PUBLISHED"
            delivered_trace_id, delivered_correlation, offset, partition = (
                await asyncio.wait_for(delivered.get(), timeout=20)
            )
            assert delivered_trace_id == trace_id
            assert delivered_correlation == correlation_id
            committed = await admin.list_consumer_group_offsets(
                namespace.group,
                partitions=[TopicPartition(namespace.topic, partition)],
            )
            committed_offset = committed[TopicPartition(namespace.topic, partition)].offset
            return trace_id, correlation_id, offset, committed_offset, evidence
    finally:
        await admin.close()
        ingress_connection.rollback()
        ingress_connection.close()
        observer.rollback()
        observer.close()


def test_real_kafka_postgres_effect_and_jaeger_trace() -> None:
    """Kafka headers, a committed effect, and OTLP spans retain one trace ID."""
    runtime = check_runtime(os.environ)
    namespace = new_namespace()
    _wait_for_jaeger(runtime.jaeger_query)
    provider, tracer = _trace_provider(runtime.otlp_endpoint)

    trace_id, correlation_id, offset, committed, evidence = asyncio.run(
        _run_faststream_probe(
            runtime,
            namespace,
            tracer,
            span_prefix="poc03",
            effect_message_id="message-poc03",
        )
    )
    assert offset >= 0
    assert committed == offset + 1
    assert evidence.visibility == (1, 1, 1)
    assert evidence.events == ["outbox-inbox-effect-visible", "ack"]
    provider.force_flush(10_000)
    trace_data = _query_trace(runtime.jaeger_query, trace_id)
    spans = {
        span["operationName"]
        for trace_object in trace_data["data"]
        for span in trace_object.get("spans", [])
    }
    assert {
        "poc03.ingress",
        "poc03.publish",
        "poc03.consume",
        "poc03.effect",
    } <= spans
    assert correlation_id.startswith("corr-")


def test_otlp_outage_does_not_prevent_effect_commit() -> None:
    """An OTLP outage cannot prevent real Kafka delivery or its durable effect."""
    runtime = check_runtime(os.environ)
    namespace = new_namespace()
    provider, tracer = _trace_provider(
        "http://127.0.0.1:4317", exporter_timeout=1
    )
    _, _, offset, committed, evidence = asyncio.run(
        _run_faststream_probe(
            runtime,
            namespace,
            tracer,
            span_prefix="poc03.outage",
            effect_message_id="outage-message",
        )
    )
    assert offset >= 0
    assert committed == offset + 1
    assert evidence.visibility == (1, 1, 1)
    assert evidence.events == ["outbox-inbox-effect-visible", "ack"]
    assert evidence.ack_elapsed is not None and evidence.ack_elapsed < 10
    flush_started = time.monotonic()
    provider.force_flush(1_000)
    assert time.monotonic() - flush_started < 2


def test_diagnostics_payload_is_not_emitted_by_live_probe() -> None:
    """The live acceptance path has no raw payload or credential in its JSON output."""
    from telemetry.propagation import diagnostics

    rendered = diagnostics(
        trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
        correlation_id="corr-poc03-live",
        payload={"password": "live-secret", "payload": "private"},
    )
    assert "live-secret" not in rendered and "private" not in rendered
    assert json.loads(rendered)["correlation_id"] == "corr-poc03-live"
