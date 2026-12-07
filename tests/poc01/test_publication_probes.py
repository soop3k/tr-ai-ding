"""P01.2 atomicity and publication failure-window probes."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from django.db import IntegrityError, transaction

from tests.poc01.probes import (
    BrokerNoAck,
    BrokerRejected,
    CrashAfterAck,
    ProbeBroker,
    ProbeDatabase,
    ProbeEvent,
    publish_one,
)


def test_domain_and_outbox_commit_together() -> None:
    database = ProbeDatabase()
    database.reset()
    event = ProbeEvent.create()

    with transaction.atomic():
        database.create_domain(event.aggregate_id)
        database.enqueue(event)

    assert database.domain_exists(event.aggregate_id)
    assert database.outbox_ids() == [event.event_id]


def test_domain_failure_rolls_back_domain_and_outbox() -> None:
    database = ProbeDatabase()
    database.reset()
    event = ProbeEvent.create()

    try:
        with transaction.atomic():
            database.create_domain(event.aggregate_id)
            database.enqueue(event)
            raise RuntimeError("domain operation failed")
    except RuntimeError:
        pass

    assert not database.domain_exists(event.aggregate_id)
    assert database.outbox_ids() == []


def test_duplicate_message_id_is_rejected_by_the_outbox_constraint() -> None:
    """The outbox rejects a second event with the same message identity."""
    database = ProbeDatabase()
    database.reset()
    first = ProbeEvent.create()
    duplicate = first.model_copy(update={"event_id": uuid4()})

    database.enqueue(first)

    with pytest.raises(IntegrityError):
        database.enqueue(duplicate)

    assert database.outbox_ids() == [first.event_id]


def test_broker_rejection_retains_unpublished_record() -> None:
    database = ProbeDatabase()
    database.reset()
    event = database.seed_event()
    broker = ProbeBroker(failure=BrokerRejected("rejected"))

    try:
        publish_one(database, broker)
    except BrokerRejected:
        pass

    assert broker.deliveries == []
    assert database.pending_ids() == [event.event_id]
    assert database.published_at(event.event_id) is None


def test_missing_broker_ack_retains_unpublished_record() -> None:
    database = ProbeDatabase()
    database.reset()
    event = database.seed_event()
    broker = ProbeBroker(failure=BrokerNoAck("no acknowledgement"))

    try:
        publish_one(database, broker)
    except BrokerNoAck:
        pass

    assert database.pending_ids() == [event.event_id]
    assert database.published_at(event.event_id) is None


def test_published_mark_is_written_only_after_broker_ack() -> None:
    database = ProbeDatabase()
    database.reset()
    event = database.seed_event()
    broker = ProbeBroker(database=database)

    publish_one(database, broker)

    assert broker.acknowledged_ids == [event.event_id]
    assert broker.published_at_during_ack == [None]
    assert broker.atomic_during_await == [False]
    assert database.published_at(event.event_id) is not None
    assert database.pending_ids() == []


def test_crash_after_ack_preserves_identity_for_duplicate_delivery() -> None:
    database = ProbeDatabase()
    database.reset()
    event = database.seed_event()
    broker = ProbeBroker(
        failure=CrashAfterAck("crashed before mark"), database=database
    )

    try:
        publish_one(database, broker)
    except CrashAfterAck:
        pass

    assert broker.acknowledged_ids == [event.event_id]
    assert broker.published_at_during_ack == [None]
    assert broker.atomic_during_await == [False]
    assert database.published_at(event.event_id) is None

    restarted_broker = ProbeBroker()
    publish_one(database, restarted_broker)

    assert [delivery.event_id for delivery in broker.deliveries] == [event.event_id]
    assert [delivery.event_id for delivery in restarted_broker.deliveries] == [
        event.event_id
    ]
    assert restarted_broker.deliveries[0].message_key == event.message_key
    assert restarted_broker.deliveries[0].payload == event.payload
    assert restarted_broker.deliveries[0].headers == event.headers
    assert restarted_broker.deliveries[0].message_id == event.message_id
    assert restarted_broker.deliveries[0].schema_version == event.schema_version
    assert restarted_broker.deliveries[0].message_type == event.message_type
    assert restarted_broker.deliveries[0].message_kind == event.message_kind
    assert restarted_broker.deliveries[0].causation_id == event.causation_id
    assert isinstance(event.message_id, UUID)
    assert event.schema_version == 1
    assert event.message_type == "RunSystemDiagnostic"
    assert event.message_kind == "COMMAND"
    assert event.causation_id is None
    assert restarted_broker.deliveries[0].correlation_id == event.correlation_id
    assert restarted_broker.deliveries[0].event_type == event.event_type
    assert restarted_broker.deliveries[0].source == event.source
    assert restarted_broker.deliveries[0].occurred_at == event.occurred_at
    assert restarted_broker.deliveries[0].timestamp == event.timestamp
    assert database.published_at(event.event_id) is not None


def test_each_probe_uses_an_isolated_schema() -> None:
    first = ProbeDatabase()
    second = ProbeDatabase()

    assert first.schema != second.schema
    first_event = first.seed_event()
    second_event = second.seed_event()

    assert first.outbox_ids() == [first_event.event_id]
    assert second.outbox_ids() == [second_event.event_id]
