"""Integration contract for the test-owned PostgreSQL Inbox adapter."""

import os

import psycopg
import pytest
from inbox_adapter import InboxAdapter, SanitizedDisposition
from poc02_harness import check_runtime, new_namespace


@pytest.fixture
def adapter() -> InboxAdapter:
    check_runtime(os.environ)
    connection = psycopg.connect(
        os.environ["POC02_DATABASE_URL"],
        connect_timeout=5,
        options="-c statement_timeout=5000",
    )
    namespace = new_namespace()
    result = InboxAdapter(connection, namespace.schema)
    result.create_schema()
    try:
        yield result
    finally:
        connection.rollback()
        with connection.transaction():
            connection.execute(f'DROP SCHEMA "{namespace.schema}" CASCADE')
        connection.close()


def test_first_delivery_commits_one_inbox_row_and_one_effect(adapter: InboxAdapter) -> None:
    applied = adapter.apply(
        message_id="message-1",
        consumer_name="diagnostics",
        effect_name="job-completed",
        effect_payload={"job_id": "job-1", "result": "ok"},
    )

    assert applied is True
    assert adapter.count("inbox") == 1
    assert adapter.count("effects") == 1


def test_duplicate_delivery_creates_no_second_effect(adapter: InboxAdapter) -> None:
    first = adapter.apply("message-1", "diagnostics", "job-completed", {"job_id": "job-1"})
    duplicate = adapter.apply("message-1", "diagnostics", "job-completed", {"job_id": "job-1"})

    assert first is True
    assert duplicate is False
    assert adapter.count("inbox") == 1
    assert adapter.count("effects") == 1


def test_terminal_inbox_outcome_update_is_rejected_by_database(
    adapter: InboxAdapter,
) -> None:
    adapter.apply("message-1", "diagnostics", "job-completed", {"job_id": "job-1"})

    with pytest.raises(psycopg.errors.RaiseException, match="immutable"), adapter.transaction():
        adapter.connection.execute(
            f'UPDATE "{adapter.schema}".inbox SET outcome = \'DISPOSED\' '
            "WHERE message_id = %s AND consumer_name = %s",
            ("message-1", "diagnostics"),
        )

    assert adapter.outcomes() == [("message-1", "diagnostics", "APPLIED")]


def test_rollback_leaves_no_effect_and_delivery_eligible(adapter: InboxAdapter) -> None:
    with pytest.raises(RuntimeError, match="before commit"):
        with adapter.transaction() as transaction:
            transaction.apply("message-1", "diagnostics", "job-completed", {"job_id": "job-1"})
            raise RuntimeError("before commit")

    assert adapter.count("inbox") == 0
    assert adapter.count("effects") == 0
    assert adapter.apply("message-1", "diagnostics", "job-completed", {"job_id": "job-1"}) is True


def test_invalid_disposition_is_sanitized_and_has_no_effect(adapter: InboxAdapter) -> None:
    disposition = SanitizedDisposition(
        topic="topic\nwith-secret",
        partition=-4,
        offset=-8,
        reason='bad\x00 envelope secret=top-secret "raw payload"',
    )

    adapter.record_disposition("message-invalid", "diagnostics", disposition)

    assert adapter.count("effects") == 0
    assert adapter.outcomes() == [("message-invalid", "diagnostics", "DISPOSED")]
    stored = adapter.disposition("message-invalid", "diagnostics")
    assert stored == ("topic with-secret", 0, 0, "bad envelope")
    assert "top-secret" not in stored[3]
    assert "raw payload" not in stored[3]


def test_disposition_lookup_is_scoped_to_consumer(adapter: InboxAdapter) -> None:
    adapter.record_disposition(
        "message-shared",
        "consumer-a",
        SanitizedDisposition.from_invalid_message("topic-a", 1, 2, "reason-a"),
    )
    adapter.record_disposition(
        "message-shared",
        "consumer-b",
        SanitizedDisposition.from_invalid_message("topic-b", 3, 4, "reason-b"),
    )

    assert adapter.disposition("message-shared", "consumer-a") == (
        "topic-a",
        1,
        2,
        "reason-a",
    )
    assert adapter.disposition("message-shared", "consumer-b") == (
        "topic-b",
        3,
        4,
        "reason-b",
    )


def test_read_helpers_do_not_commit_caller_transaction(adapter: InboxAdapter) -> None:
    with pytest.raises(RuntimeError, match="rollback"):
        with adapter.transaction() as transaction:
            transaction._apply(
                "message-uncommitted",
                "diagnostics",
                "job-completed",
                {"job_id": "job-1"},
            )
            assert transaction.count("inbox") == 1
            raise RuntimeError("rollback")

    adapter.connection.rollback()
    assert adapter.count("inbox") == 0


def test_schema_has_no_delayed_retry_or_replacement_queue_columns(adapter: InboxAdapter) -> None:
    columns = adapter.columns()

    assert columns == {
        "inbox": {
            "message_id",
            "consumer_name",
            "outcome",
            "topic",
            "partition",
            "offset",
            "reason",
        },
        "effects": {"inbox_message_id", "consumer_name", "effect_name", "effect_payload"},
    }
