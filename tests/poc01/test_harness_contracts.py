"""Test-first contracts for the isolated POC01 compatibility harness."""

from __future__ import annotations

import inspect

from python_outbox_core import IEventPublisher, IOutboxEvent, IOutboxRepository

from tests.poc01.harness import runtime_versions


def test_runtime_versions_capture_the_poc01_dependencies_and_database() -> None:
    """The harness reports every dependency required to reproduce P01.1."""
    versions = runtime_versions()

    assert versions.python
    assert versions.django
    assert versions.psycopg
    assert versions.postgresql.startswith("PostgreSQL ")
    assert versions.python_outbox_core == "0.1.0"


def test_repository_contract_is_async_and_does_not_commit() -> None:
    """The adapter can own persistence while the caller owns the transaction."""
    for method_name in ("add_event", "get_unpublished", "mark_published"):
        method = getattr(IOutboxRepository, method_name)
        assert inspect.iscoroutinefunction(method)

    add_event_docs = inspect.getdoc(IOutboxRepository.add_event) or ""
    assert "Does NOT commit transaction" in add_event_docs


def test_publisher_contract_is_async_and_broker_agnostic() -> None:
    """The approved package exposes a narrow async publisher port."""
    assert inspect.iscoroutinefunction(IEventPublisher.publish)
    assert list(inspect.signature(IEventPublisher.publish).parameters) == [
        "self",
        "message",
    ]


def test_event_contract_preserves_identity_and_partition_key() -> None:
    """Events provide stable identity and a deterministic broker partition key."""
    required_fields = {
        "event_id",
        "event_type",
        "aggregate_id",
        "occurred_at",
        "source",
    }
    assert required_fields <= set(IOutboxEvent.model_fields)
    assert IOutboxEvent.get_partition_key.__doc__
