"""Test-only PostgreSQL and broker probes for POC01 P01.2."""

from __future__ import annotations

import asyncio
import json
import weakref
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from asgiref.sync import async_to_sync, sync_to_async
from django.db import connection
from pydantic import Field
from python_outbox_core import IEventPublisher, IOutboxEvent, IOutboxRepository
from psycopg.types.json import Jsonb

from tests.poc01.harness import configure_django


class ProbeEvent(IOutboxEvent):
    """Event carrying the metadata that publication must preserve."""

    message_key: str
    message_id: UUID
    schema_version: int
    message_type: str
    message_kind: str
    causation_id: UUID | None
    payload: dict[str, Any] = Field(default_factory=dict)
    headers: dict[str, str] = Field(default_factory=dict)
    timestamp: datetime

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
            message_id=uuid4(),
            schema_version=1,
            message_type="RunSystemDiagnostic",
            message_kind="COMMAND",
            causation_id=None,
            payload={"message_id": str(event_id), "mode": "SUCCESS"},
            headers={"traceparent": "00-abc-001-01", "x-correlation-id": "corr-1"},
            timestamp=datetime.now(timezone.utc),
        )

    def to_message(self) -> dict[str, Any]:
        return {
            "event_id": str(self.event_id),
            "message_id": str(self.message_id),
            "schema_version": self.schema_version,
            "message_type": self.message_type,
            "message_kind": self.message_kind,
            "causation_id": (
                str(self.causation_id) if self.causation_id is not None else None
            ),
            "event_type": self.event_type,
            "aggregate_id": self.aggregate_id,
            "correlation_id": str(self.correlation_id),
            "source": self.source,
            "occurred_at": self.occurred_at.isoformat(),
            "timestamp": self.timestamp.isoformat(),
            "message_key": self.message_key,
            "payload": self.payload,
            "headers": self.headers,
        }


class ProbeRepository(IOutboxRepository):
    """Small repository using the Django connection owned by transaction.atomic."""

    async def add_event(self, event: IOutboxEvent) -> None:
        assert isinstance(event, ProbeEvent)
        message = event.to_message()
        await sync_to_async(self._add_event, thread_sensitive=True)(event, message)

    def _add_event(self, event: ProbeEvent, message: dict[str, Any]) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                INSERT INTO {self.outbox_table}
                    (event_id, message_id, schema_version, message_type,
                     message_kind, causation_id, aggregate_id, correlation_id, event_type,
                     source,
                     occurred_at, timestamp, message_key, payload, headers, created_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    event.event_id,
                    event.message_id,
                    event.schema_version,
                    event.message_type,
                    event.message_kind,
                    event.causation_id,
                    event.aggregate_id,
                    event.correlation_id,
                    event.event_type,
                    event.source,
                    event.occurred_at,
                    event.timestamp,
                    event.message_key,
                    Jsonb(message["payload"]),
                    Jsonb(message["headers"]),
                    event.timestamp,
                ],
            )

    async def get_unpublished(
        self, limit: int = 100, offset: int = 0
    ) -> list[ProbeEvent]:
        rows = await sync_to_async(self._get_unpublished, thread_sensitive=True)(
            limit, offset
        )
        return [
            ProbeEvent(
                event_id=row[0],
                message_id=row[1],
                schema_version=row[2],
                message_type=row[3],
                message_kind=row[4],
                causation_id=row[5],
                aggregate_id=str(row[6]),
                correlation_id=row[7],
                event_type=row[8],
                source=row[9],
                occurred_at=row[10],
                timestamp=row[11],
                message_key=row[12],
                payload=json.loads(row[13]) if isinstance(row[13], str) else row[13],
                headers=json.loads(row[14]) if isinstance(row[14], str) else row[14],
            )
            for row in rows
        ]

    def _get_unpublished(self, limit: int, offset: int) -> list[tuple[Any, ...]]:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                    SELECT event_id, message_id, schema_version, message_type,
                       message_kind, causation_id, aggregate_id, correlation_id, event_type,
                       source, occurred_at, timestamp, message_key, payload, headers
                FROM {self.outbox_table}
                WHERE published_at IS NULL
                ORDER BY occurred_at ASC, event_id ASC
                LIMIT %s OFFSET %s
                """,
                [limit, offset],
            )
            return cursor.fetchall()

    async def mark_published(self, event_id: UUID) -> None:
        await sync_to_async(self._mark_published, thread_sensitive=True)(event_id)

    def _mark_published(self, event_id: UUID) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                f"UPDATE {self.outbox_table} SET published_at = %s WHERE event_id = %s",
                [datetime.now(timezone.utc), event_id],
            )

    async def count_unpublished(self) -> int:
        return await sync_to_async(self._count_unpublished, thread_sensitive=True)()

    def _count_unpublished(self) -> int:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT count(*) FROM {self.outbox_table} WHERE published_at IS NULL")
            return int(cursor.fetchone()[0])

    async def mark_failed(self, event_id: UUID, error_message: str) -> None:
        raise NotImplementedError("P01.2 does not exercise permanent failure state")


class ProbeDatabase:
    """Owns only the test schema and calls the approved async repository contract."""

    _instances: weakref.WeakSet["ProbeDatabase"] = weakref.WeakSet()

    def __init__(self) -> None:
        configure_django()
        self.schema = f"poc01_{uuid4().hex}"
        self.domain_table = self._qualified("domain")
        self.outbox_table = self._qualified("outbox")
        self.repository = ProbeRepository()
        self.repository.domain_table = self.domain_table
        self.repository.outbox_table = self.outbox_table
        self._ensure_schema()
        self._instances.add(self)

    def _qualified(self, table: str) -> str:
        return f'{connection.ops.quote_name(self.schema)}.{connection.ops.quote_name(table)}'

    def _ensure_schema(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                f"""
                CREATE SCHEMA {connection.ops.quote_name(self.schema)};
                CREATE TABLE {self.domain_table} (
                    aggregate_id uuid PRIMARY KEY,
                    created_at timestamptz NOT NULL DEFAULT now()
                );
                CREATE TABLE {self.outbox_table} (
                    event_id uuid PRIMARY KEY,
                    message_id uuid NOT NULL UNIQUE,
                    schema_version integer NOT NULL,
                    message_type text NOT NULL,
                    message_kind text NOT NULL,
                    causation_id uuid NULL,
                    aggregate_id uuid NOT NULL,
                    correlation_id uuid NOT NULL,
                    event_type text NOT NULL,
                    source text NOT NULL,
                    occurred_at timestamptz NOT NULL,
                    timestamp timestamptz NOT NULL,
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
            cursor.execute(f"TRUNCATE TABLE {self.outbox_table}, {self.domain_table}")

    def close(self) -> None:
        if self.schema is None:
            return
        with connection.cursor() as cursor:
            cursor.execute(f"DROP SCHEMA {connection.ops.quote_name(self.schema)} CASCADE")
        self.schema = None

    def create_domain(self, aggregate_id: str) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                f"INSERT INTO {self.domain_table} (aggregate_id) VALUES (%s)",
                [aggregate_id],
            )

    def domain_exists(self, aggregate_id: str) -> bool:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT 1 FROM {self.domain_table} WHERE aggregate_id = %s",
                [aggregate_id],
            )
            return cursor.fetchone() is not None

    def enqueue(self, event: ProbeEvent) -> None:
        async_to_sync(self.repository.add_event)(event)

    def seed_event(self) -> ProbeEvent:
        event = ProbeEvent.create()
        self.enqueue(event)
        return event

    def outbox_ids(self) -> list[UUID]:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT event_id FROM {self.outbox_table} ORDER BY created_at")
            return [row[0] for row in cursor.fetchall()]

    def pending_ids(self) -> list[UUID]:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT event_id FROM {self.outbox_table} "
                "WHERE published_at IS NULL ORDER BY created_at"
            )
            return [row[0] for row in cursor.fetchall()]

    def published_at(self, event_id: UUID) -> datetime | None:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT published_at FROM {self.outbox_table} WHERE event_id = %s",
                [event_id],
            )
            return cursor.fetchone()[0]


@dataclass(frozen=True)
class Delivery:
    event_id: UUID
    message_id: UUID
    schema_version: int
    message_type: str
    message_kind: str
    causation_id: UUID | None
    correlation_id: UUID
    event_type: str
    source: str
    occurred_at: datetime
    timestamp: datetime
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

    def __init__(
        self,
        failure: BrokerError | None = None,
        database: ProbeDatabase | None = None,
    ) -> None:
        self.failure = failure
        self.database = database
        self.deliveries: list[Delivery] = []
        self.acknowledged_ids: list[UUID] = []
        self.published_at_during_ack: list[datetime | None] = []
        self.atomic_during_await: list[bool] = []

    async def publish(self, message: dict[str, Any]) -> None:
        delivery = Delivery(
            event_id=UUID(message["event_id"]),
            message_id=UUID(message["message_id"]),
            schema_version=message["schema_version"],
            message_type=message["message_type"],
            message_kind=message["message_kind"],
            causation_id=(
                UUID(message["causation_id"])
                if message["causation_id"] is not None
                else None
            ),
            correlation_id=UUID(message["correlation_id"]),
            event_type=message["event_type"],
            source=message["source"],
            occurred_at=datetime.fromisoformat(message["occurred_at"]),
            timestamp=datetime.fromisoformat(message["timestamp"]),
            message_key=message["message_key"],
            payload=message["payload"],
            headers=message["headers"],
        )
        if isinstance(self.failure, BrokerRejected):
            raise self.failure

        self.deliveries.append(delivery)
        await asyncio.sleep(0)
        self.atomic_during_await.append(connection.in_atomic_block)
        if self.database is not None:
            published_at = await sync_to_async(
                self.database.published_at, thread_sensitive=True
            )(delivery.event_id)
            self.published_at_during_ack.append(published_at)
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
