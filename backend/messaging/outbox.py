from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Protocol

from asgiref.sync import sync_to_async
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from opentelemetry import trace

from telemetry.propagation import context_from_headers
from telemetry.runtime import configure_telemetry


OUTBOX_PUBLISH_FAILED = "OUTBOX_PUBLISH_FAILED"


@dataclass(frozen=True)
class OutboxRecord:
    message_id: str
    topic: str
    key: str
    body: dict[str, Any]
    headers: dict[str, str]


class OutboxStore(Protocol):
    async def pending(self, limit: int) -> list[OutboxRecord]: ...

    async def mark_published(self, message_id: str) -> None: ...


class DjangoOutboxStore:
    """Read committed rows and update publication state in short transactions."""

    lease_seconds = 60

    @sync_to_async(thread_sensitive=True)
    def pending(self, limit: int) -> list[OutboxRecord]:
        from jobs.models import Outbox

        now = timezone.now()
        records: list[OutboxRecord] = []
        with transaction.atomic():
            rows = list(
                Outbox.objects.select_for_update(skip_locked=True)
                .filter(published_at__isnull=True)
                .filter(Q(lease_until__isnull=True) | Q(lease_until__lte=now))
                .order_by("created_at", "message_id")[:limit]
            )
            lease_until = now + timedelta(seconds=self.lease_seconds)
            for row in rows:
                row.claimed_at = now
                row.lease_until = lease_until
                row.attempts += 1
                row.save(update_fields=["claimed_at", "lease_until", "attempts"])
                records.append(
                    OutboxRecord(
                        message_id=str(row.message_id),
                        topic=row.topic,
                        key=row.message_key,
                        body=row.payload,
                        headers={str(k): str(v) for k, v in (row.headers or {}).items()},
                    )
                )
        return records

    @sync_to_async(thread_sensitive=True)
    def mark_published(self, message_id: str) -> None:
        from jobs.models import Outbox

        Outbox.objects.filter(message_id=message_id, published_at__isnull=True).update(
            published_at=timezone.now(), claimed_at=None, lease_until=None, last_error=""
        )

    @sync_to_async(thread_sensitive=True)
    def release(self, message_id: str, error: str) -> None:
        from jobs.models import Outbox

        Outbox.objects.filter(message_id=message_id, published_at__isnull=True).update(
            claimed_at=None, lease_until=None, last_error=error[:512]
        )


class OutboxPublisherAdapter:
    """Publish committed outbox records and acknowledge them after Kafka accepts them."""

    def __init__(self, broker: Any, store: OutboxStore | None = None) -> None:
        configure_telemetry()
        self.broker = broker
        self.store = store or DjangoOutboxStore()
        self.tracer = trace.get_tracer("traiding.outbox")

    async def publish_once(self, *, limit: int = 100) -> int:
        count = 0
        for record in await self.store.pending(limit):
            try:
                context = context_from_headers(record.headers) or None
                with self.tracer.start_as_current_span(
                    "outbox.publish",
                    context=context,
                    record_exception=False,
                    set_status_on_exception=False,
                ) as span:
                    span.set_attribute("messaging.system", "kafka")
                    span.set_attribute("messaging.destination.name", record.topic)
                    try:
                        await self.broker.publish(
                            topic=record.topic,
                            key=record.key.encode("utf-8"),
                            message=record.body,
                            headers=record.headers,
                        )
                    except Exception:
                        span.set_status(trace.StatusCode.ERROR)
                        raise
            except Exception:
                release = getattr(self.store, "release", None)
                if release is not None:
                    await release(record.message_id, OUTBOX_PUBLISH_FAILED)
                raise
            await self.store.mark_published(record.message_id)
            count += 1
        return count


def build_broker() -> Any:
    from faststream.kafka import KafkaBroker

    return KafkaBroker(os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092"))
