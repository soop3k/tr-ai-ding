"""Market-data side of the Job Registry handoff."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import transaction

from .models import ImportRun, ProviderMapping
from .provider_port import (
    Adjustment,
    CapabilityError,
    DataRequest,
    Feed,
    Instrument,
    InstrumentType,
    Interval,
    ProviderErrorCode,
)
from .service import MarketDataService

if TYPE_CHECKING:
    from .import_flow import FetchedMarketImport


def load_import_request(job_id: UUID) -> DataRequest:
    run = ImportRun.objects.select_related("instrument", "job").get(job_id=job_id)
    instrument = run.instrument
    provider_symbol = run.provider_symbol
    if provider_symbol is None and "provider_symbol" not in run.job.payload:
        provider_symbol = verified_alpaca_symbol(instrument.pk, instrument.exchange)
    if provider_symbol is None or instrument.currency != "USD":
        raise CapabilityError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "no verified US stock/ETF mapping"
        )

    # Pre-increment queued rows may have no materialized window. Anchor any
    # missing endpoint to creation, never to the start of the current attempt.
    end = run.requested_to or run.created_at
    start = run.requested_from or end - timedelta(days=30)
    try:
        return DataRequest(
            instrument=Instrument(
                provider_symbol,
                instrument.exchange,
                InstrumentType(instrument.instrument_type),
                instrument.currency,
                instrument.timezone,
            ),
            interval=Interval(run.interval),
            start=start.astimezone(timezone.utc),
            end=end.astimezone(timezone.utc),
            feed=Feed(run.feed),
            adjustment=Adjustment(run.adjustment),
        )
    except ValueError:
        raise CapabilityError(
            ProviderErrorCode.DATA_INCOMPATIBLE, "invalid import snapshot"
        ) from None


def verified_alpaca_symbol(instrument_id: UUID, venue: str) -> str | None:
    return (
        ProviderMapping.objects.filter(
            instrument_id=instrument_id,
            provider="ALPACA",
            venue=venue,
            verification_status=ProviderMapping.VerificationStatus.VERIFIED,
        )
        .values_list("provider_symbol", flat=True)
        .first()
    )


@transaction.atomic
def persist_fetched_import(job_id: UUID, fetched: FetchedMarketImport) -> dict[str, object]:
    """Persist only while the registry caller holds the fenced job lock."""
    run = (
        ImportRun.objects.select_for_update(of=("self",))
        .select_related("instrument")
        .get(job_id=job_id)
    )
    service = MarketDataService()
    result = fetched.result
    candles = result.candles
    provenance = result.provenance
    summary = service.upsert_candles(run.instrument, run.interval, result)
    quality = sorted({flag for candle in candles for flag in candle.quality_flags})
    if fetched.missing_count:
        quality = sorted({*quality, "MISSING_BARS", "PARTIAL_RANGE"})
    observations = {"request_count": result.request_count, "quality_flags": quality}
    ImportRun.objects.filter(pk=run.pk).update(
        provider_symbol=provenance.provider_symbol,
        providers=[provenance.provider.upper()],
        fallback_decisions=fetched.route.get("fallback_decisions", []),
        request_observations=observations,
    )
    service.finalize_import_run(
        run,
        inserted=summary.inserted,
        updated=summary.updated,
        missing=fetched.missing_count,
        actual_from=min((candle.open_time for candle in candles), default=None),
        actual_to=max((candle.close_time for candle in candles), default=None),
        selected_route=fetched.route,
        issues=["verified session bars are missing"] if fetched.missing_count else [],
    )
    return {
        "import_id": str(run.pk),
        "inserted": summary.inserted,
        "updated": summary.updated,
        "candles": summary.inserted + summary.updated,
        "selected_route": fetched.route,
        "quality_flags": quality,
    }


def start_import_run(job_id: UUID, now: datetime) -> None:
    runs = ImportRun.objects.filter(job_id=job_id)
    runs.update(status=ImportRun.Status.RUNNING, finished_at=None, issues=[])
    runs.filter(started_at__isnull=True).update(started_at=now)


def resolve_failed_import_run(
    job_id: UUID, *, now: datetime, error_code: str, will_retry: bool = False
) -> None:
    ImportRun.objects.filter(job_id=job_id).update(
        status=ImportRun.Status.PENDING if will_retry else ImportRun.Status.FAILED,
        finished_at=None if will_retry else now,
        issues=[error_code],
    )
