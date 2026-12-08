from __future__ import annotations

import asyncio

import pytest

from jobs.management.commands import publish_job_outbox
from jobs.models import Outbox
from messaging.outbox import OutboxPublisherAdapter


pytestmark = pytest.mark.unit


def test_publisher_command_stops_faststream_broker_after_publish(monkeypatch):
    events: list[str] = []

    class Broker:
        async def start(self):
            events.append("start")

        async def stop(self):
            events.append("stop")

    class Publisher:
        def __init__(self, broker):
            assert isinstance(broker, Broker)

        async def publish_once(self):
            events.append("publish")
            return 0

    monkeypatch.setattr(publish_job_outbox, "build_broker", Broker)
    monkeypatch.setattr(publish_job_outbox, "OutboxPublisherAdapter", Publisher)

    assert asyncio.run(publish_job_outbox.Command._publish_once()) == 0
    assert events == ["start", "publish", "stop"]


@pytest.mark.django_db(transaction=True)
def test_publisher_stores_only_safe_error_after_failed_send() -> None:
    marker = "poc03-private-broker-db-marker"
    row = Outbox.objects.create(topic="system.commands", message_key="job-1")

    class RejectingBroker:
        async def publish(self, **kwargs):
            raise RuntimeError(marker)

    with pytest.raises(RuntimeError, match=marker):
        asyncio.run(OutboxPublisherAdapter(RejectingBroker()).publish_once())

    row.refresh_from_db()
    assert row.published_at is None
    assert row.claimed_at is None
    assert row.lease_until is None
    assert row.attempts == 1
    assert marker not in (row.last_error or "")
    assert row.last_error == "OUTBOX_PUBLISH_FAILED"


@pytest.mark.parametrize("once", [True, False], ids=["once", "poll"])
def test_publisher_cli_exits_failed_with_only_safe_error(monkeypatch, capsys, once) -> None:
    marker = "poc03-private-broker-cli-marker"
    events: list[str] = []

    class RejectingBroker:
        async def start(self):
            events.append("start")

        async def stop(self):
            events.append("stop")

    async def fail_publish(self):
        events.append("publish")
        raise RuntimeError(marker)

    monkeypatch.setattr(publish_job_outbox, "build_broker", RejectingBroker)
    monkeypatch.setattr(OutboxPublisherAdapter, "publish_once", fail_publish)
    args = ["manage.py", "publish_job_outbox"]
    if once:
        args.append("--once")

    try:
        publish_job_outbox.Command().run_from_argv(args)
    except Exception as exc:
        pytest.fail(f"Raw exception reached the CLI boundary: {exc}")
    except SystemExit as exc:
        assert exc.code == 1
    else:
        pytest.fail("A failed publish must exit nonzero")

    assert events == ["start", "publish", "stop"]
    output = capsys.readouterr()
    assert marker not in output.out + output.err
    assert output.err.strip() == "CommandError: OUTBOX_PUBLISH_FAILED"
