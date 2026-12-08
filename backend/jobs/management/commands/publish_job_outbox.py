from __future__ import annotations

import asyncio
from threading import Event, Thread
import time
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from jobs.heartbeats import touch_process_heartbeat
from jobs.models import ProcessHeartbeat
from messaging.outbox import OUTBOX_PUBLISH_FAILED, OutboxPublisherAdapter, build_broker


class Command(BaseCommand):
    help = "Publish committed outbox rows to Kafka."

    def add_arguments(self, parser: Any) -> None:
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--poll-seconds", type=float, default=1.0)

    @staticmethod
    async def _publish_once() -> int:
        broker = build_broker()
        await broker.start()
        try:
            return await OutboxPublisherAdapter(broker).publish_once()
        finally:
            await broker.stop()

    def handle(self, *args: Any, **options: Any) -> None:
        try:
            if options["once"]:
                asyncio.run(self._publish_once())
                return
            instance_id = f"outbox-{uuid4()}"
            stop = Event()
            heartbeat = Thread(
                target=self._heartbeat_loop,
                args=(stop, instance_id),
                name="outbox-health-heartbeat",
                daemon=True,
            )
            heartbeat.start()
            try:
                while True:
                    if not asyncio.run(self._publish_once()):
                        time.sleep(max(options["poll_seconds"], 0.1))
            finally:
                stop.set()
                heartbeat.join(timeout=2)
        except Exception:
            raise CommandError(OUTBOX_PUBLISH_FAILED) from None

    @staticmethod
    def _heartbeat_loop(stop: Event, instance_id: str) -> None:
        while True:
            try:
                touch_process_heartbeat(ProcessHeartbeat.Role.OUTBOX_PUBLISHER, instance_id)
            except Exception:  # noqa: BLE001 - liveness must not interrupt publishing
                pass
            if stop.wait(settings.HEALTH_PROCESS_HEARTBEAT_INTERVAL):
                return
