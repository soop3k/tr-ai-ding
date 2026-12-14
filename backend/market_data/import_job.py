"""Market-data side of the Job Registry handoff."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import TYPE_CHECKING
from uuid import UUID

from django.db import transaction

from .models import ImportRun, Instrument as InstrumentModel, ProviderMapping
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
from .twelve_capability import canonical_twelve_exchange, load_twelve_capability

if TYPE_CHECKING:
    from .import_flow import FetchedMarketImport


def load_import_request(job_id: UUID) -> DataRequest:
    run = ImportRun.objects.select_related("instrument", "job").get(job_id=job_id)
    instrument = run.instrument
    provider_symbol = run.provider_symbol
    mapped_venue = run.job.payload.get("provider_venue", instrument.exchange)
    if provider_symbol is None and "provider_symbol" not in run.job.payload:
        mapping = verified_import_mapping(instrument, run.provider)
        if mapping is not None:
            provider_symbol, mapped_venue = mapping.provider_symbol, mapping.venue
    if provider_symbol is None or (run.provider == "ALPACA" and instrument.currency != "USD"):
        raise CapabilityError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "no verified instrument mapping"
        )

    # Pre-increment queued rows may have no materialized window. Anchor any
    # missing endpoint to creation, never to the start of the current attempt.
    end = run.requested_to or run.created_at
    start = run.requested_from or end - timedelta(days=30)
    try:
        return DataRequest(
            instrument=_canonical_instrument(instrument),
            interval=Interval(run.interval),
            start=start.astimezone(timezone.utc),
            end=end.astimezone(timezone.utc),
            feed=Feed(run.feed),
            adjustment=Adjustment(run.adjustment),
            provider_symbol=provider_symbol,
            provider_venue=mapped_venue,
        )
    except ValueError:
        raise CapabilityError(
            ProviderErrorCode.DATA_INCOMPATIBLE, "invalid import snapshot"
        ) from None


def _canonical_instrument(instrument: InstrumentModel) -> Instrument:
    return Instrument(
        instrument.ticker,
        instrument.exchange,
        InstrumentType(instrument.instrument_type),
        instrument.currency,
        instrument.timezone,
    )


def verified_twelve_default_window(
    instrument: InstrumentModel,
    provider_venue: str,
) -> tuple[datetime, datetime] | None:
    try:
        candidates = load_twelve_capability(_canonical_instrument(instrument), provider_venue)
    except ValueError:
        return None
    if candidates:
        start, end = candidates[0].coverage_start, candidates[0].coverage_end
        if start is not None and end is not None:
            return start, end
    return None


def verified_import_mapping(
    instrument: InstrumentModel, provider: str, venue: str | None = None
) -> ProviderMapping | None:
    mappings = ProviderMapping.objects.filter(
        instrument=instrument,
        provider=provider,
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    if venue is not None:
        mappings = mappings.filter(venue=venue)
    if provider == "ALPACA":
        return mappings.filter(venue=instrument.exchange).first()
    compatible = [
        mapping
        for mapping in mappings.order_by("venue")[:2]
        if canonical_twelve_exchange(
            mapping.venue,
            instrument.currency,
            instrument.instrument_type,
            instrument.timezone,
        )
        == instrument.exchange
        or mapping.venue == instrument.exchange
    ]
    return compatible[0] if len(compatible) == 1 else None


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
    summary = service.upsert_candles(run.instrument, run.interval, result, preserve_closed=True)
    quality = sorted({flag for candle in candles for flag in candle.quality_flags})
    if fetched.missing_count:
        quality = sorted({*quality, "MISSING_BARS", "PARTIAL_RANGE"})
    observations = {"request_count": result.request_count, "quality_flags": quality}
    observations["session_coverage"] = fetched.session_coverage
    if fetched.session_coverage == "unknown":
        quality = sorted({*quality, "SESSION_UNKNOWN"})
        observations["quality_flags"] = quality
    ImportRun.objects.filter(pk=run.pk).update(
        provider=provenance.provider.upper(),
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
        issues=(
            ["MISSING_BARS", "PARTIAL_RANGE"]
            if fetched.missing_count
            else ["SESSION_UNKNOWN"]
            if fetched.session_coverage == "unknown"
            else []
        ),
    )
    return {
        "import_id": str(run.pk),
        "inserted": summary.inserted,
        "updated": summary.updated,
        "candles": summary.inserted + summary.updated,
        "selected_route": fetched.route,
        "quality_flags": quality,
        "session_coverage": fetched.session_coverage,
    }


def start_import_run(job_id: UUID, now: datetime) -> None:
    runs = ImportRun.objects.filter(job_id=job_id)
    runs.update(status=ImportRun.Status.RUNNING, finished_at=None, issues=[])
    runs.filter(started_at__isnull=True).update(started_at=now)


def resolve_failed_import_run(
    job_id: UUID,
    *,
    now: datetime,
    error_code: str,
    will_retry: bool = False,
    fallback_decisions: tuple[dict[str, str], ...] = (),
) -> None:
    ImportRun.objects.filter(job_id=job_id).update(
        status=ImportRun.Status.PENDING if will_retry else ImportRun.Status.FAILED,
        finished_at=None if will_retry else now,
        issues=[error_code],
        fallback_decisions=list(fallback_decisions),
    )
