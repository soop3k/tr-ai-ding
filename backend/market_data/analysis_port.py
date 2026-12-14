"""Existing Market Data persistence/routing boundary used by full analysis."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Literal
from uuid import UUID

from django.conf import settings
from django.db import transaction

from market_data.import_job import _canonical_instrument, verified_import_mapping
from market_data.models import Candle, Instrument
from market_data.provider import MarketProviderError, NotConfigured
from market_data.provider_port import Adjustment, DataRequest, Feed, Interval, ProviderError
from market_data.quote_service import (
    UnsupportedMarketRead,
    fundamentals_result,
    provider_for,
    quote_result,
)
from market_data.service import MarketDataService
from market_data.session_calendar import expected_xnys_daily_labels
from market_data.twelve_capability import load_twelve_capability


class AnalysisAcquisitionError(ValueError):
    """Stable market failure code; contains no provider response text."""

    def __init__(self, code: str, retry_after_seconds: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.retry_after_seconds = retry_after_seconds


@dataclass(frozen=True)
class AcquisitionSummary:
    closed_candles_saved: int = 0
    issue: str | None = None


@dataclass(frozen=True)
class AnalysisWindow:
    instrument_id: UUID
    interval: Interval
    start: datetime
    end: datetime
    limit: int


@dataclass(frozen=True)
class AnalysisBars:
    rows: tuple[dict[str, object], ...]
    coverage: Literal["COMPLETE", "PARTIAL", "UNKNOWN"]


@dataclass(frozen=True)
class AnalysisFacts:
    quote: dict[str, object] | None = None
    fundamentals: dict[str, object] | None = None
    quote_unsupported: bool = False
    fundamentals_unsupported: bool = False


def instrument_exists(instrument_id: UUID) -> bool:
    return Instrument.objects.filter(pk=instrument_id).exists()


def analysis_instrument(instrument_id: UUID) -> dict[str, object]:
    row = _load_instrument(instrument_id)
    # Historical equity registrations used US_EQUITY for the stock type.
    kind = (
        Instrument.InstrumentType.STOCK
        if row.instrument_type == Instrument.InstrumentType.US_EQUITY
        else row.instrument_type
    )
    return {
        "id": row.pk,
        "ticker": row.ticker,
        "venue": row.exchange,
        "currency": row.currency,
        "kind": kind,
        "timezone": row.timezone,
    }


def _load_instrument(instrument_id: UUID) -> Instrument:
    try:
        return Instrument.objects.get(pk=instrument_id)
    except Instrument.DoesNotExist:
        raise AnalysisAcquisitionError("ANALYSIS_INVALID_EVIDENCE") from None


def _rows(window: AnalysisWindow) -> list[Candle]:
    # Separate provider variants are never mixed. The caller either has one
    # already compatible series or must explicitly choose a narrower range.
    result = list(
        Candle.objects.filter(
            instrument_id=window.instrument_id,
            interval=window.interval.value,
            open_time__gte=window.start,
            close_time__lte=window.end,
            is_closed=True,
        ).order_by("open_time")[: window.limit + 1]
    )
    if len(result) > window.limit:
        raise AnalysisAcquisitionError("ANALYSIS_INPUT_LIMIT_EXCEEDED")
    if (
        len(
            {
                (
                    row.provider,
                    row.feed,
                    row.adjustment,
                    row.price_basis,
                    row.currency,
                    row.provider_symbol,
                )
                for row in result
            }
        )
        > 1
    ):
        raise AnalysisAcquisitionError("DATA_INCOMPATIBLE")
    return result


def _expected(
    instrument: Instrument, window: AnalysisWindow, provider: str
) -> tuple[datetime, ...] | None:
    if (
        instrument.exchange == "XNYS"
        and instrument.timezone == "America/New_York"
        and window.interval is Interval.DAY
    ):
        calendar = expected_xnys_daily_labels(window.start, window.end)
        return calendar.opens if calendar.verified else None
    if provider == "TWELVE_DATA":
        mapping = verified_import_mapping(instrument, provider)
        if mapping is not None:
            canonical = _canonical_instrument(instrument)
            candidates = load_twelve_capability(canonical, mapping.venue)
            for candidate in candidates:
                if (
                    candidate.instrument == canonical
                    and window.interval in candidate.intervals
                    and candidate.session_opens
                    and candidate.coverage_start is not None
                    and candidate.coverage_end is not None
                    and candidate.coverage_start <= window.start
                    and window.end <= candidate.coverage_end
                ):
                    return tuple(
                        opening
                        for opening in candidate.session_opens
                        if window.start <= opening < window.end
                    )
    return None


def analysis_bars(window: AnalysisWindow) -> AnalysisBars:
    instrument = _load_instrument(window.instrument_id)
    rows = _rows(window)
    provider = rows[0].provider if rows else _default_provider(instrument)
    expected = _expected(instrument, window, provider)
    coverage: Literal["COMPLETE", "PARTIAL", "UNKNOWN"] = "UNKNOWN"
    if expected is not None:
        coverage = "COMPLETE" if set(expected) <= {row.open_time for row in rows} else "PARTIAL"
    return AnalysisBars(
        rows=tuple(
            {
                "open_time": row.open_time,
                "close_time": row.close_time,
                "open": row.open,
                "high": row.high,
                "low": row.low,
                "close": row.close,
                "volume": row.volume,
                "provider": row.provider,
                "provider_symbol": row.provider_symbol,
                "feed": row.feed,
                "adjustment": row.adjustment,
                "price_basis": row.price_basis,
                "currency": row.currency,
                "adapter_version": row.adapter_version or "unknown",
                "fetched_at": row.fetched_at,
                "delayed": row.delayed,
                "stale": row.stale,
                "quality_flags": row.quality_flags,
            }
            for row in rows
        ),
        coverage=coverage,
    )


def _default_provider(instrument: Instrument) -> str:
    configured = settings.MARKET_DATA_PROVIDER_CONFIGURED
    if configured.get("ALPACA") and verified_import_mapping(instrument, "ALPACA"):
        return "ALPACA"
    if configured.get("TWELVE_DATA") and verified_import_mapping(instrument, "TWELVE_DATA"):
        return "TWELVE_DATA"
    return "ALPACA"


def fill_analysis_gaps(
    window: AnalysisWindow,
    *,
    fence: Callable[[], None],
    fetch_uncovered_edges: bool = False,
) -> AcquisitionSummary:
    """Reuse the existing import fetch and upsert, without a second import job.

    The same Kafka subscriber handles analysis and market import, retaining
    its provider-admission lane and observed backoff. Only a fenced caller
    may apply fetched rows, after all external network I/O has completed.
    """
    instrument = _load_instrument(window.instrument_id)
    existing = _rows(window)
    provider = existing[0].provider if existing else _default_provider(instrument)
    if provider not in {"ALPACA", "TWELVE_DATA"}:
        raise AnalysisAcquisitionError("DATA_INCOMPATIBLE")
    expected = _expected(instrument, window, provider)
    ranges: tuple[tuple[datetime, datetime], ...] = ((window.start, window.end),)
    if existing and expected is None:
        if not fetch_uncovered_edges:
            return AcquisitionSummary()
        # Without a verified session calendar, only fetch the uncovered edges.
        ranges = tuple(
            (start, end)
            for start, end in (
                (window.start, existing[0].open_time),
                (existing[-1].close_time, window.end),
            )
            if start < end
        )
        if not ranges:
            return AcquisitionSummary()
    if expected is not None and set(expected) <= {row.open_time for row in existing}:
        return AcquisitionSummary()
    mapping = verified_import_mapping(instrument, provider)
    if mapping is None or not settings.MARKET_DATA_PROVIDER_CONFIGURED.get(provider):
        return AcquisitionSummary(issue="NO_VERIFIED_DATA_ROUTE")
    if existing and existing[0].provider_symbol.upper() != mapping.provider_symbol.upper():
        raise AnalysisAcquisitionError("DATA_INCOMPATIBLE")
    try:
        feed = (
            Feed(existing[0].feed)
            if existing
            else (
                Feed.TWELVE_DATA
                if provider == "TWELVE_DATA"
                else Feed(settings.MARKET_DATA_ALPACA_FEED)
            )
        )
        adjustment = Adjustment(existing[0].adjustment) if existing else Adjustment.RAW
        canonical = _canonical_instrument(instrument)
    except ValueError:
        raise AnalysisAcquisitionError("DATA_INCOMPATIBLE") from None
    from market_data.import_flow import MarketImportFailure, _fetch

    covered = {row.open_time for row in existing}
    pages = []
    issue = None
    for start, end in ranges:
        request = DataRequest(
            instrument=canonical,
            interval=window.interval,
            start=start,
            end=end,
            feed=feed,
            adjustment=adjustment,
            provider_symbol=mapping.provider_symbol,
            provider_venue=mapping.venue,
            limit=window.limit + int(fetch_uncovered_edges),
        )
        if fetch_uncovered_edges and provider == "TWELVE_DATA":
            fetched = _fetch(request, required_provider=provider, allow_registered_twelve=True)
        else:
            fetched = _fetch(request, required_provider=provider)
        if isinstance(fetched, MarketImportFailure):
            if fetched.code == "UNSUPPORTED_CAPABILITY":
                issue = fetched.code
                continue
            raise AnalysisAcquisitionError(fetched.code, fetched.retry_after_seconds)
        if existing and fetched.result.candles and existing[0].price_basis != "PROVIDER":
            raise AnalysisAcquisitionError("DATA_INCOMPATIBLE")
        if fetch_uncovered_edges:
            candles = tuple(
                candle
                for candle in fetched.result.candles
                if candle.is_closed
                and start <= candle.open_time < end
                and candle.close_time <= window.end
            )
            covered.update(candle.open_time for candle in candles)
            if len(covered) > window.limit:
                raise AnalysisAcquisitionError("ANALYSIS_INPUT_LIMIT_EXCEEDED")
            if not candles:
                continue
            pages.append(replace(fetched.result, candles=candles))
        else:
            pages.append(fetched.result)
    if not pages:
        return AcquisitionSummary(issue=issue or "NO_CLOSED_CANDLES_RETURNED")
    with transaction.atomic():
        fence()
        service = MarketDataService()
        written = 0
        for result in pages:
            saved = service.upsert_candles(
                instrument, window.interval.value, result, preserve_closed=True
            )
            written += saved.inserted + saved.updated
    return AcquisitionSummary(written, issue)


def analysis_facts(instrument_id: UUID) -> AnalysisFacts:
    instrument = _load_instrument(instrument_id)
    quote = None
    fundamentals = None
    quote_unsupported = fundamentals_unsupported = False
    provider = _default_provider(instrument)
    try:
        quote = quote_result(instrument, provider, provider_for(provider, "quote"))
    except UnsupportedMarketRead:
        quote_unsupported = True
    except (NotConfigured, MarketProviderError, ProviderError):
        pass
    try:
        fundamentals = fundamentals_result(
            instrument,
            "TWELVE_DATA",
            provider_for("TWELVE_DATA", "fundamentals"),
        )
    except UnsupportedMarketRead:
        fundamentals_unsupported = True
    except (NotConfigured, MarketProviderError, ProviderError):
        pass
    return AnalysisFacts(quote, fundamentals, quote_unsupported, fundamentals_unsupported)
