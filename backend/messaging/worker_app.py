from __future__ import annotations

import os
import asyncio
from uuid import uuid4

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django

django.setup()

from faststream import FastStream  # noqa: E402

from jobs.worker import JobWorker  # noqa: E402
from jobs.heartbeats import maintain_process_heartbeat  # noqa: E402
from jobs.models import ProcessHeartbeat  # noqa: E402
from django.conf import settings  # noqa: E402

from .consumer import register_job_consumer  # noqa: E402
from .outbox import build_broker  # noqa: E402

broker = build_broker()
register_job_consumer(broker, JobWorker())
app = FastStream(broker)
_health_heartbeat_stop: asyncio.Event | None = None
_health_heartbeat_task: asyncio.Task[None] | None = None


@app.on_startup
async def start_health_heartbeat() -> None:
    global _health_heartbeat_stop, _health_heartbeat_task
    _health_heartbeat_stop = asyncio.Event()
    _health_heartbeat_task = asyncio.create_task(
        maintain_process_heartbeat(
            ProcessHeartbeat.Role.WORKER,
            f"worker-{uuid4()}",
            _health_heartbeat_stop,
            settings.HEALTH_PROCESS_HEARTBEAT_INTERVAL,
        )
    )


@app.on_shutdown
async def stop_health_heartbeat() -> None:
    global _health_heartbeat_stop, _health_heartbeat_task
    if _health_heartbeat_stop is not None:
        _health_heartbeat_stop.set()
    if _health_heartbeat_task is not None:
        await _health_heartbeat_task
    _health_heartbeat_stop = None
    _health_heartbeat_task = None
