"""Project-owned PostgreSQL Inbox/effect adapter for the POC02 proof."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any

from psycopg import Connection, sql
from psycopg.types.json import Jsonb

_OUTCOMES = ("APPLIED", "IGNORED", "DISPOSED")
_TABLES = frozenset(("inbox", "effects"))


@dataclass(frozen=True)
class SanitizedDisposition:
    topic: str
    partition: int
    offset: int
    reason: str

    @classmethod
    def from_invalid_message(
        cls, topic: str, partition: int, offset: int, reason: str
    ) -> SanitizedDisposition:
        return cls(
            topic=_sanitize_text(topic, fallback="unknown-topic", limit=200),
            partition=max(partition, 0),
            offset=max(offset, 0),
            reason=_sanitize_reason(reason),
        )


class InboxAdapter:
    """Keep Inbox outcome and application effect in one PostgreSQL transaction."""

    def __init__(self, connection: Connection[Any], schema: str) -> None:
        if not re.fullmatch(r"poc02[a-f0-9]{32}_schema", schema):
            raise ValueError("schema must be a generated POC02 namespace")
        self.connection = connection
        self.schema = schema
        self._schema = sql.Identifier(schema)

    def create_schema(self) -> None:
        with self.connection.transaction():
            self.connection.execute(sql.SQL("CREATE SCHEMA {} ").format(self._schema))
            self.connection.execute(
                sql.SQL(
                    """
                    CREATE TABLE {}.inbox (
                        message_id text NOT NULL,
                        consumer_name text NOT NULL,
                        outcome text NOT NULL CHECK (outcome IN ('APPLIED', 'IGNORED', 'DISPOSED')),
                        topic text,
                        partition integer,
                        "offset" bigint,
                        reason text,
                        PRIMARY KEY (message_id, consumer_name)
                    )
                    """
                ).format(self._schema)
            )
            self.connection.execute(
                sql.SQL(
                    """
                    CREATE TABLE {}.effects (
                        inbox_message_id text NOT NULL,
                        consumer_name text NOT NULL,
                        effect_name text NOT NULL,
                        effect_payload jsonb NOT NULL,
                        PRIMARY KEY (inbox_message_id, consumer_name),
                        FOREIGN KEY (inbox_message_id, consumer_name)
                            REFERENCES {}.inbox (message_id, consumer_name)
                    )
                    """
                ).format(self._schema, self._schema)
            )
            self.connection.execute(
                sql.SQL(
                    """
                    CREATE FUNCTION {}.prevent_inbox_outcome_update()
                    RETURNS trigger
                    LANGUAGE plpgsql
                    AS $function$
                    BEGIN
                        IF NEW.outcome IS DISTINCT FROM OLD.outcome THEN
                            RAISE EXCEPTION 'terminal inbox outcome is immutable';
                        END IF;
                        RETURN NEW;
                    END;
                    $function$
                    """
                ).format(self._schema)
            )
            self.connection.execute(
                sql.SQL(
                    """
                    CREATE TRIGGER inbox_outcome_immutable
                    BEFORE UPDATE OF outcome ON {}.inbox
                    FOR EACH ROW
                    EXECUTE FUNCTION {}.prevent_inbox_outcome_update()
                    """
                ).format(self._schema, self._schema)
            )

    @contextmanager
    def transaction(self) -> Iterator[InboxAdapter]:
        with self.connection.transaction():
            yield self

    def apply(
        self,
        message_id: str,
        consumer_name: str,
        effect_name: str,
        effect_payload: dict[str, Any],
    ) -> bool:
        with self.transaction() as transaction:
            return transaction._apply(message_id, consumer_name, effect_name, effect_payload)

    def _apply(
        self,
        message_id: str,
        consumer_name: str,
        effect_name: str,
        effect_payload: dict[str, Any],
    ) -> bool:
        inserted = self.connection.execute(
            sql.SQL(
                """
                INSERT INTO {}.inbox (message_id, consumer_name, outcome)
                VALUES (%s, %s, 'APPLIED')
                ON CONFLICT (message_id, consumer_name) DO NOTHING
                RETURNING message_id
                """
            ).format(self._schema),
            (message_id, consumer_name),
        ).fetchone()
        if inserted is None:
            return False
        self.connection.execute(
            sql.SQL(
                """INSERT INTO {}.effects
                 (inbox_message_id, consumer_name, effect_name, effect_payload)
                 VALUES (%s, %s, %s, %s)"""
            ).format(self._schema),
            (message_id, consumer_name, effect_name, Jsonb(effect_payload)),
        )
        return True

    def insert_outcome(
        self, message_id: str, consumer_name: str, outcome: str, reason: str
    ) -> None:
        if outcome not in _OUTCOMES:
            raise ValueError("unsupported terminal outcome")
        self.connection.execute(
            sql.SQL(
                """INSERT INTO {}.inbox (message_id, consumer_name, outcome, reason)
                 VALUES (%s, %s, %s, %s)"""
            ).format(self._schema),
            (message_id, consumer_name, outcome, _sanitize_reason(reason)),
        )

    def record_disposition(
        self, message_id: str, consumer_name: str, disposition: SanitizedDisposition
    ) -> None:
        safe_disposition = SanitizedDisposition.from_invalid_message(
            disposition.topic,
            disposition.partition,
            disposition.offset,
            disposition.reason,
        )
        with self.transaction():
            self.insert_outcome(
                message_id,
                consumer_name,
                "DISPOSED",
                safe_disposition.reason,
            )
            self.connection.execute(
                sql.SQL(
                    """UPDATE {}.inbox SET topic = %s, partition = %s, "offset" = %s
                     WHERE message_id = %s AND consumer_name = %s"""
                ).format(self._schema),
                (
                    safe_disposition.topic,
                    safe_disposition.partition,
                    safe_disposition.offset,
                    message_id,
                    consumer_name,
                ),
            )

    def count(self, table: str) -> int:
        if table not in _TABLES:
            raise ValueError("unknown adapter table")
        result = self.connection.execute(
            sql.SQL("SELECT count(*) FROM {}.{}").format(self._schema, sql.Identifier(table))
        ).fetchone()[0]
        return result

    def outcomes(self) -> list[tuple[str, str, str]]:
        result = self.connection.execute(
            sql.SQL(
                """SELECT message_id, consumer_name, outcome FROM {}.inbox
                 ORDER BY message_id"""
            ).format(self._schema)
        ).fetchall()
        return result

    def disposition(self, message_id: str, consumer_name: str) -> tuple[str, int, int, str]:
        result = self.connection.execute(
            sql.SQL(
                """SELECT topic, partition, "offset", reason FROM {}.inbox
                 WHERE message_id = %s AND consumer_name = %s"""
            ).format(self._schema),
            (message_id, consumer_name),
        ).fetchone()
        return result

    def columns(self) -> dict[str, set[str]]:
        rows = self.connection.execute(
            """
            SELECT table_name, column_name
            FROM information_schema.columns
            WHERE table_schema = %s
            ORDER BY table_name, ordinal_position
            """,
            (self.schema,),
        ).fetchall()
        return {table: {column for actual, column in rows if actual == table} for table in _TABLES}


def _sanitize_text(value: str, *, fallback: str, limit: int) -> str:
    cleaned = re.sub(r"[\x00-\x1f\x7f]", " ", str(value))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return (cleaned or fallback)[:limit]


def _sanitize_reason(value: str) -> str:
    cleaned = _sanitize_text(value, fallback="invalid message", limit=200)
    cleaned = re.sub(r"secret\s*=\s*\S+", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'"[^"]*"', "", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip() or "invalid message"
