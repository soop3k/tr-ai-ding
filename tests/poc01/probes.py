"""Test-only PostgreSQL and broker probes for POC01 P01.2."""

from __future__ import annotations

import asyncio
import json
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from django.db import connection
from pydantic import Field
from python_outbox_core import IEventPublisher, IOutboxEvent, IOutboxRepository
from psycopg.types.json import Jsonb

from tests.poc01.harness import configure_django


class ProbeEvent(IOutboxEvent):
    """Event carrying the metadata that publication must preserve."""

    message_key: str
    payload: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)

    @classmethod
    def create(cls) -> "ProbeEvent":
        event_id = uuid4()
        return cls(
            event_id=event_id,
            event_type="traiding.poc01.probe",
            aggregate_id=str(uuid4()),
            occurred_at=datetime.now(timezone.utc),
            source="poc01",
            correlation_id=uuid4(),
            message_key=f"job-{uuid4()}",
            payload={"message_id": str(event_id), "mode": "SUCCESS"},
            headers={"traceparent": "00-abc-001-01", "x-correlation-id": "corr-1"},
        )

    def to_message(self) -> dict[str, Any]:
        return {
            "event_id": str(self.event_id),
            "event_type": self.event_type,
            "aggregate_id": self.aggregate_id,
            "message_key": self.message_key,
            "payload": self.payload,
            "headers": self.headers,
        }


class ProbeRepository(IOutboxRepository):
    """Small repository using the Django connection owned by transaction.atomic."""

    async def add_event(self, event: IOutboxEvent) -> None:
        assert isinstance(event, ProbeEvent)
        message = event.to_message()
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO poc01_probe_outbox
                    (event_id, aggregate_id, message_key, payload, headers, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                [
                    event.event_id,
                    event.aggregate_id,
                    event.message_key,
                    Jsonb(message["payload"]),
                    Jsonb(message["headers"]),
                    event.occurred_at,
                ],
            )

    async def get_unpublished(
        self, limit: int = 100, offset: int = 0
    ) -> list[ProbeEvent]:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT event_id, aggregate_id, message_key, payload, headers, created_at
                FROM poc01_probe_outbox
                WHERE published_at IS NULL
                ORDER BY created_at ASC, event_id ASC
                LIMIT %s OFFSET %s
                """,
                [limit, offset],
            )
            rows = cursor.fetchall()
        return [
            ProbeEvent(
                event_id=row[0],
                event_type="traiding.poc01.probe",
                aggregate_id=str(row[1]),
                occurred_at=row[5],
                source="poc01",
                message_key=row[2],
                payload=json.loads(row[3]) if isinstance(row[3], str) else row[3],
                headers=json.loads(row[4]) if isinstance(row[4], str) else row[4],
            )
            for row in rows
        ]

    async def mark_published(self, event_id: UUID) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE poc01_probe_outbox SET published_at = %s WHERE event_id = %s",
                [datetime.now(timezone.utc), event_id],
            )

    async def count_unpublished(self) -> int:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM poc01_probe_outbox WHERE published_at IS NULL"
            )
            return int(cursor.fetchone()[0])

    async def mark_failed(self, event_id: UUID, error_message: str) -> None:
        raise NotImplementedError("P01.2 does not exercise permanent failure state")


class ProbeDatabase:
    """Owns only the test schema and calls the approved async repository contract."""

    def __init__(self) -> None:
        # The approved repository contract is async, while this probe must use
        # Django's same-thread connection inside transaction.atomic().
        os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")
        configure_django()
        self.repository = ProbeRepository()
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS poc01_probe_domain (
                    aggregate_id uuid PRIMARY KEY,
                    created_at timestamptz NOT NULL DEFAULT now()
                );
                CREATE TABLE IF NOT EXISTS poc01_probe_outbox (
                    event_id uuid PRIMARY KEY,
                    aggregate_id uuid NOT NULL,
                    message_key text NOT NULL,
                    payload jsonb NOT NULL,
                    headers jsonb NOT NULL,
                    created_at timestamptz NOT NULL,
                    published_at timestamptz NULL
                );
                """
            )

    def reset(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM poc01_probe_outbox")
            cursor.execute("DELETE FROM poc01_probe_domain")

    def create_domain(self, aggregate_id: str) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO poc01_probe_domain (aggregate_id) VALUES (%s)",
                [aggregate_id],
            )

    def domain_exists(self, aggregate_id: str) -> bool:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM poc01_probe_domain WHERE aggregate_id = %s",
                [aggregate_id],
            )
            return cursor.fetchone() is not None

    def enqueue(self, event: ProbeEvent) -> None:
        _run_without_suspending(self.repository.add_event(event))

    def seed_event(self) -> ProbeEvent:
        event = ProbeEvent.create()
        self.enqueue(event)
        return event

    def outbox_ids(self) -> list[UUID]:
        with connection.cursor() as cursor:
            cursor.execute("SELECT event_id FROM poc01_probe_outbox ORDER BY created_at")
            return [row[0] for row in cursor.fetchall()]

    def pending_ids(self) -> list[UUID]:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT event_id FROM poc01_probe_outbox "
                "WHERE published_at IS NULL ORDER BY created_at"
            )
            return [row[0] for row in cursor.fetchall()]

    def published_at(self, event_id: UUID) -> datetime | None:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT published_at FROM poc01_probe_outbox WHERE event_id = %s",
                [event_id],
            )
            return cursor.fetchone()[0]


def _run_without_suspending(coroutine: Any) -> Any:
    """Run the async repository call inline while retaining Django's transaction."""
    try:
        coroutine.send(None)
    except StopIteration as completed:
        return completed.value
    coroutine.close()
    raise AssertionError("repository call suspended inside transaction.atomic")


@dataclass(frozen=True)
class Delivery:
    event_id: UUID
    message_key: str
    payload: dict[str, Any]
    headers: dict[str, str]


class BrokerError(RuntimeError):
    """Base class for deterministic broker outcomes."""


class BrokerRejected(BrokerError):
    pass


class BrokerNoAck(BrokerError):
    pass


class CrashAfterAck(BrokerError):
    pass


class ProbeBroker(IEventPublisher):
    """A deterministic broker probe, not a queue or retry scheduler."""

    def __init__(self, failure: BrokerError | None = None) -> None:
        self.failure = failure
        self.deliveries: list[Delivery] = []
        self.acknowledged_ids: list[UUID] = []

    async def publish(self, message: dict[str, Any]) -> None:
        delivery = Delivery(
            event_id=UUID(message["event_id"]),
            message_key=message["message_key"],
            payload=message["payload"],
            headers=message["headers"],
        )
        if isinstance(self.failure, BrokerRejected):
            raise self.failure

        self.deliveries.append(delivery)
        if isinstance(self.failure, BrokerNoAck):
            raise self.failure

        self.acknowledged_ids.append(delivery.event_id)
        if isinstance(self.failure, CrashAfterAck):
            raise self.failure


def publish_one(database: ProbeDatabase, broker: ProbeBroker) -> None:
    """Publish one pending row and mark it only after publish returns."""

    async def _publish() -> None:
        events = await database.repository.get_unpublished(limit=1)
        assert len(events) == 1
        event = events[0]
        await broker.publish(event.to_message())
        await database.repository.mark_published(event.event_id)

    asyncio.run(_publish())
