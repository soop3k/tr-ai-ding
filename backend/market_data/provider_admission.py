"""Shared rolling request and in-flight limits at market HTTP boundaries."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
import logging
from threading import Event, Thread
from uuid import uuid4

from django.conf import settings
from django.db import DatabaseError, connections, transaction
from django.utils import timezone

from .models import ProviderAdmissionState
from .provider_port import ProviderError, ProviderErrorCode

logger = logging.getLogger(__name__)

_RATE_WINDOW = timedelta(minutes=1)
# Renew while the request is in flight; abandon only when the owner stops renewing.
_SLOT_LEASE = timedelta(minutes=5)
_RENEW_SECONDS = 30


@transaction.atomic(durable=True)
def _admit(provider: str, token: str) -> None:
    state, _ = ProviderAdmissionState.objects.select_for_update().get_or_create(provider=provider)
    now = timezone.now()
    cutoff = now - _RATE_WINDOW
    recent = [stamp for stamp in state.request_starts if datetime.fromisoformat(stamp) > cutoff]
    leases = {
        key: expiry
        for key, expiry in state.active_slots.items()
        if datetime.fromisoformat(expiry) > now
    }
    limit, parallel = {
        "ALPACA": (settings.ALPACA_REQUESTS_PER_MINUTE, settings.ALPACA_REQUEST_CONCURRENCY),
        "TWELVE_DATA": (
            settings.TWELVE_DATA_REQUESTS_PER_MINUTE,
            settings.TWELVE_DATA_REQUEST_CONCURRENCY,
        ),
    }[provider]
    if len(recent) >= limit or len(leases) >= parallel:
        raise ProviderError(
            ProviderErrorCode.RATE_LIMITED,
            "Shared market-data request limit reached",
            retry_after_seconds=1
            if len(recent) < limit
            else max(
                1, int((datetime.fromisoformat(recent[0]) + _RATE_WINDOW - now).total_seconds()) + 1
            ),
            provider=provider,
        )
    state.request_starts = [*recent, now.isoformat()]
    state.active_slots = {**leases, token: (now + _SLOT_LEASE).isoformat()}
    state.save(update_fields=["request_starts", "active_slots"])


@transaction.atomic(durable=True)
def _renew(provider: str, token: str) -> bool:
    state = ProviderAdmissionState.objects.select_for_update().get(provider=provider)
    now = timezone.now()
    expiry = state.active_slots.get(token)
    if expiry is None or datetime.fromisoformat(expiry) <= now:
        return False
    state.active_slots[token] = (now + _SLOT_LEASE).isoformat()
    state.save(update_fields=["active_slots"])
    return True


def _keep_slot(provider: str, token: str, done: Event) -> None:
    try:
        while not done.wait(_RENEW_SECONDS):
            try:
                if not _renew(provider, token):
                    return
            except DatabaseError:
                logger.warning("Market-data request slot renewal unavailable")
                connections.close_all()
    finally:
        connections.close_all()


@transaction.atomic(durable=True)
def _release(provider: str, token: str) -> None:
    state = ProviderAdmissionState.objects.select_for_update().get(provider=provider)
    if token in state.active_slots:
        state.active_slots = {
            key: value for key, value in state.active_slots.items() if key != token
        }
        state.save(update_fields=["active_slots"])


@contextmanager
def provider_request_slot(provider: str) -> Iterator[None]:
    if not settings.MARKET_DATA_SHARED_LIMITS:
        yield
        return
    token = uuid4().hex
    try:
        _admit(provider, token)
    except DatabaseError:
        raise ProviderError(
            ProviderErrorCode.PROVIDER_UNAVAILABLE,
            "Shared market-data admission is unavailable",
            provider=provider,
        ) from None
    done = Event()
    renewal = Thread(
        target=_keep_slot, args=(provider, token, done), name="provider-slot-renewal", daemon=True
    )
    try:
        renewal.start()
        # The state transaction commits before network I/O.
        yield
    finally:
        done.set()
        try:
            _release(provider, token)
        except DatabaseError:
            # Do not mask the provider outcome or grant an extra slot. Its lease remains held.
            logger.warning("Market-data request slot release deferred to expiry")
