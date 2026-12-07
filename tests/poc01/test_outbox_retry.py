"""P01.3 immediate bounded retry probe."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from tests.poc01.probes import ProbeDatabase, ProbeEvent
from tests.poc01.probes import BrokerNoAck, ProbeBroker, publish_one


def test_unpublished_record_is_selectable_on_a_later_bounded_sweep() -> None:
    """An unacknowledged row remains selectable without delayed scheduling."""
    database = ProbeDatabase()
    database.reset()
    event = database.seed_event()
    broker = ProbeBroker(failure=BrokerNoAck("no acknowledgement"))

    try:
        publish_one(database, broker)
    except BrokerNoAck:
        pass

    later_sweep = bounded_retry_sweep(database)

    assert [selected.event_id for selected in later_sweep] == [event.event_id]
    assert database.pending_ids() == [event.event_id]


def test_unpublished_events_are_selected_by_occurred_at() -> None:
    """A bounded sweep selects pending events in their occurrence order."""
    database = ProbeDatabase()
    database.reset()
    occurred_at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    inserted_first = ProbeEvent.create().model_copy(
        update={"occurred_at": occurred_at + timedelta(minutes=1)}
    )
    inserted_second = ProbeEvent.create().model_copy(
        update={"occurred_at": occurred_at}
    )
    database.enqueue(inserted_first)
    database.enqueue(inserted_second)

    selected = asyncio.run(database.repository.get_unpublished(limit=2))

    assert [event.event_id for event in selected] == [
        inserted_second.event_id,
        inserted_first.event_id,
    ]


def bounded_retry_sweep(database: ProbeDatabase) -> list[ProbeEvent]:
    """Select one pending event during a later bounded immediate-retry sweep."""
    return asyncio.run(database.repository.get_unpublished(limit=1))
