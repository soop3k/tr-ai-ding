from __future__ import annotations

import asyncio
from datetime import datetime

from asgiref.sync import sync_to_async
from django.utils import timezone

from .models import ProcessHeartbeat


def touch_process_heartbeat(
    role: str, instance_id: str, *, started_at: datetime | None = None
) -> None:
    now = timezone.now()
    heartbeat, created = ProcessHeartbeat.objects.get_or_create(
        role=role,
        defaults={
            "instance_id": instance_id,
            "started_at": started_at or now,
            "heartbeat_at": now,
        },
    )
    if not created:
        heartbeat.instance_id = instance_id
        heartbeat.heartbeat_at = now
        heartbeat.save(update_fields=("instance_id", "heartbeat_at"))


async def maintain_process_heartbeat(
    role: str,
    instance_id: str,
    stop: asyncio.Event,
    interval_seconds: float,
) -> None:
    await sync_to_async(touch_process_heartbeat, thread_sensitive=True)(role, instance_id)
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=interval_seconds)
        except TimeoutError:
            await sync_to_async(touch_process_heartbeat, thread_sensitive=True)(role, instance_id)
