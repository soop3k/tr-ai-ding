"""P01.2 atomicity and publication failure-window probes."""

from __future__ import annotations

from uuid import uuid4

from django.db import transaction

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
    broker = ProbeBroker()

    publish_one(database, broker)

    assert broker.acknowledged_ids == [event.event_id]
    assert database.published_at(event.event_id) is not None
    assert database.pending_ids() == []


def test_crash_after_ack_preserves_identity_for_duplicate_delivery() -> None:
    database = ProbeDatabase()
    database.reset()
    event = database.seed_event()
    broker = ProbeBroker(failure=CrashAfterAck("crashed before mark"))

    try:
        publish_one(database, broker)
    except CrashAfterAck:
        pass

    assert broker.acknowledged_ids == [event.event_id]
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
    assert database.published_at(event.event_id) is not None
