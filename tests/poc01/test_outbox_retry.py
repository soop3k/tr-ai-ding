"""P01.3 immediate bounded retry probe."""

from __future__ import annotations

import asyncio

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


def bounded_retry_sweep(database: ProbeDatabase) -> list[ProbeEvent]:
    """Select one pending event during a later bounded immediate-retry sweep."""
    return asyncio.run(database.repository.get_unpublished(limit=1))
