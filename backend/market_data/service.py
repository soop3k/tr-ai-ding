"""Application services for capability routing and durable market imports.

Provider adapters only exchange the typed values from :mod:`provider_port` with
this module.  Network calls stay outside database transactions; persistence is
atomic and safe to repeat after a worker retry.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from math import ceil
from typing import Iterable, TypedDict, Unpack

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Candle as CandleModel
from .models import ImportRun, Instrument as InstrumentModel, SourceStatus
from .provider_port import (
    CapabilityError,
    DataRequest,
    Feed,
    MarketDataProvider,
    ProviderCapability,
    ProviderErrorCode,
    ProviderResult,
    validate_capability,
)


def observed_quota_backoff(provider: str, feed: Feed) -> int | None:
    """Hold only a provider-declared, unexpired zero-quota observation."""
    now = timezone.now()
    reset = (
        SourceStatus.objects.filter(
            provider=provider,
            feed=feed.value,
            market="US",
            quota_remaining=0,
            quota_reset_at__gt=now,
        )
        .values_list("quota_reset_at", flat=True)
        .first()
    )
    return ceil((reset - now).total_seconds()) if reset else None


class RouteSelectionError(CapabilityError):
    """No configured provider can satisfy the complete request semantics."""


class IncompatibleRoute(RouteSelectionError):
    """A provider was present but its feed/adjustment semantics cannot be used."""


@dataclass(frozen=True, slots=True)
class SelectedRoute:
    provider: MarketDataProvider
    capability: ProviderCapability
    request: DataRequest

    @property
    def name(self) -> str:
        return self.provider.name

    def as_dict(self) -> dict[str, object]:
        capability = self.capability
        return {
            "provider": self.provider.name.upper(),
            "feed": self.request.feed.value,
            "adjustment": self.request.adjustment.value,
            "entitlement": capability.entitlement,
        }


@dataclass(frozen=True, slots=True)
class UpsertSummary:
    inserted: int = 0
    updated: int = 0


class MarketDataService:
    """Capability resolver and transactional market-data persistence seam."""

    def __init__(self, providers: Iterable[MarketDataProvider] = ()) -> None:
        self.providers = tuple(providers)

    def select_route(self, request: DataRequest) -> SelectedRoute:
        """Select the first compatible, configured capability deterministically.

        A provider is never selected merely because it exists: every hard
        request dimension must be advertised by its capability record.
        """
        saw_incompatible = False
        for provider in self.providers:
            for capability in provider.capabilities():
                try:
                    validate_capability(request, capability)
                except CapabilityError as error:
                    if error.code.value == "DATA_INCOMPATIBLE":
                        saw_incompatible = True
                    continue
                return SelectedRoute(provider=provider, capability=capability, request=request)
        if saw_incompatible:
            raise IncompatibleRoute(
                code=_data_incompatible_code(),
                message="no provider route supports the requested feed and adjustment",
            )
        raise RouteSelectionError(
            code=_unsupported_capability_code(),
            message="no configured provider capability supports the request",
        )

    @transaction.atomic
    def upsert_candles(
        self,
        instrument: InstrumentModel,
        interval: str,
        result: ProviderResult,
        *,
        preserve_closed: bool = False,
    ) -> UpsertSummary:
        """Upsert a normalized provider page without duplicate effects.

        The unique model key includes feed and adjustment, so a retry or an
        overlapping page updates the same methodology-specific candle rather
        than creating a second series.
        """
        provenance = result.provenance
        fetched_at = provenance.fetched_at or timezone.now()
        unique_candles = {candle.open_time: candle for candle in result.candles}
        inserted = updated = 0
        for normalized in unique_candles.values():
            lookup = {
                "instrument": instrument,
                "interval": interval,
                "open_time": normalized.open_time,
                "feed": provenance.feed.value,
                "adjustment": provenance.adjustment.value,
            }
            defaults = {
                "close_time": normalized.close_time,
                "open": normalized.open,
                "high": normalized.high,
                "low": normalized.low,
                "close": normalized.close,
                "volume": normalized.volume,
                "currency": instrument.currency,
                "price_basis": "PROVIDER",
                "provider": provenance.provider,
                "provider_symbol": provenance.provider_symbol,
                "delayed": provenance.delayed,
                "stale": False,
                "fetched_at": fetched_at,
                "adapter_version": provenance.adapter_version,
                "is_closed": normalized.is_closed,
                "quality_flags": list(normalized.quality_flags),
            }
            try:
                with transaction.atomic():
                    candle, created = CandleModel.objects.select_for_update().get_or_create(
                        defaults=defaults, **lookup
                    )
            except IntegrityError:
                # Another importer won the insert race.  Lock and apply the
                # same deterministic update in the surrounding transaction.
                candle = CandleModel.objects.select_for_update().get(**lookup)
                created = False
            if created:
                inserted += 1
            else:
                if preserve_closed and candle.is_closed:
                    # A previously persisted closed bar is already verified
                    # coverage for this exact feed/adjustment identity.
                    continue
                for field, value in defaults.items():
                    setattr(candle, field, value)
                candle.save(
                    update_fields=[*defaults, "updated_at"]
                    if hasattr(candle, "updated_at")
                    else list(defaults)
                )
                updated += 1
        return UpsertSummary(inserted=inserted, updated=updated)

    @transaction.atomic
    def finalize_import_run(
        self,
        run: ImportRun,
        *,
        inserted: int = 0,
        updated: int = 0,
        missing: int = 0,
        actual_from: datetime | None = None,
        actual_to: datetime | None = None,
        status: str = ImportRun.Status.COMPLETED,
        issues: list[str] | None = None,
        selected_route: dict[str, object] | None = None,
    ) -> ImportRun:
        """Atomically checkpoint a terminal import; repeated calls are no-ops."""
        locked = ImportRun.objects.select_for_update().get(pk=run.pk)
        if locked.status in (ImportRun.Status.COMPLETED, ImportRun.Status.FAILED):
            return locked
        locked.status = status
        locked.inserted_count = inserted
        locked.updated_count = updated
        locked.missing_count = missing
        if actual_from is not None:
            locked.actual_from = actual_from
        if actual_to is not None:
            locked.actual_to = actual_to
        if issues is not None:
            locked.issues = list(issues)
        if selected_route is not None:
            locked.selected_route = dict(selected_route)
        locked.finished_at = timezone.now()
        locked.save(
            update_fields=[
                "status",
                "inserted_count",
                "updated_count",
                "missing_count",
                "actual_from",
                "actual_to",
                "issues",
                "selected_route",
                "finished_at",
            ]
        )
        return locked


def _unsupported_capability_code() -> ProviderErrorCode:
    return ProviderErrorCode.UNSUPPORTED_CAPABILITY


def _data_incompatible_code() -> ProviderErrorCode:
    return ProviderErrorCode.DATA_INCOMPATIBLE


__all__ = [
    "IncompatibleRoute",
    "MarketDataService",
    "RouteSelectionError",
    "SelectedRoute",
    "UpsertSummary",
    "finalize_import_run",
    "select_route",
    "upsert_candles",
]


def select_route(request: DataRequest, providers: Iterable[MarketDataProvider]) -> SelectedRoute:
    """Functional convenience wrapper for callers that do not retain a service."""
    return MarketDataService(providers).select_route(request)


def upsert_candles(
    instrument: InstrumentModel, interval: str, result: ProviderResult
) -> UpsertSummary:
    """Persist one normalized provider page using the application service."""
    return MarketDataService().upsert_candles(instrument, interval, result)


class _FinalizeImportRunKwargs(TypedDict, total=False):
    inserted: int
    updated: int
    missing: int
    actual_from: datetime | None
    actual_to: datetime | None
    status: str
    issues: list[str] | None
    selected_route: dict[str, object] | None


def finalize_import_run(run: ImportRun, **kwargs: Unpack[_FinalizeImportRunKwargs]) -> ImportRun:
    """Finalize an import run with the same idempotency guarantees as the service."""
    return MarketDataService().finalize_import_run(run, **kwargs)
