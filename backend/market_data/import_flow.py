"""Python-only CrewAI fetch step. The worker persists only fenced results."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from crewai.flow.flow import Flow, start
from pydantic import BaseModel

from .provider_port import (
    CapabilityError,
    Candle,
    DataRequest,
    Feed,
    Interval,
    MarketDataProvider,
    ProviderError,
    ProviderErrorCode,
    ProviderProvenance,
    ProviderResult,
    validate_capability,
)
from .providers.alpaca import AlpacaStockHistoricalAdapter
from .providers.twelve_data import TwelveDataAdapter
from .session_calendar import expected_xnys_daily_labels
from .service import observed_quota_backoff
from .twelve_capability import load_twelve_capability, load_twelve_import_capability


MARKET_IMPORT_STEP = "market_import"


@dataclass(frozen=True, slots=True)
class FetchedMarketImport:
    result: ProviderResult
    route: dict[str, object]
    missing_count: int = 0
    session_coverage: str = "unknown"


@dataclass(frozen=True, slots=True)
class MarketImportFailure:
    code: str
    fallback_decisions: tuple[dict[str, str], ...] = ()
    retry_after_seconds: int | None = None


def _fetch(
    request: DataRequest,
    *,
    required_provider: str | None = None,
    allow_registered_twelve: bool = False,
) -> FetchedMarketImport | MarketImportFailure:
    # Construct and call the provider in the same thread. Neither this step nor
    # a late SDK response owns a database transaction or can write an effect.
    try:
        from django.conf import settings

        providers: list[MarketDataProvider] = []
        if required_provider in (None, "ALPACA") and settings.MARKET_DATA_PROVIDER_CONFIGURED.get(
            "ALPACA"
        ):
            providers.append(
                AlpacaStockHistoricalAdapter(
                    api_key=settings.MARKET_DATA_ALPACA_API_KEY,
                    api_secret=settings.MARKET_DATA_ALPACA_API_SECRET,
                    feed=Feed.IEX if request.feed is Feed.IEX else settings.MARKET_DATA_ALPACA_FEED,
                )
            )
        if required_provider in (
            None,
            "TWELVE_DATA",
        ) and settings.MARKET_DATA_PROVIDER_CONFIGURED.get("TWELVE_DATA"):
            capabilities = tuple(
                candidate
                for candidate in load_twelve_capability(request.instrument, request.venue)
                if candidate.supports(request)
            )
            if not capabilities and (required_provider is None or allow_registered_twelve):
                capabilities = load_twelve_import_capability(request)
            providers.append(
                TwelveDataAdapter(
                    api_key=settings.MARKET_DATA_TWELVE_DATA_API_KEY,
                    verified=capabilities,
                )
            )
        return _fetch_with_providers(request, tuple(providers), backoff=observed_quota_backoff)
    except (CapabilityError, ProviderError) as error:
        return MarketImportFailure(error.code.value)
    except Exception:
        # Never pass provider exception objects or response bodies to CrewAI.
        return MarketImportFailure("FLOW_STEP_FAILED")


def _fetch_with_providers(
    request: DataRequest,
    providers: tuple[MarketDataProvider, ...],
    *,
    backoff: Callable[[str, Feed], int | None] | None = None,
) -> FetchedMarketImport | MarketImportFailure:
    """Use only explicitly compatible capabilities; transient failures may try peers."""
    last_error: ProviderError | None = None
    fallback_decisions: list[dict[str, str]] = []
    incompatible_peers: set[str] = set()
    attempted_capability = None
    for provider in providers:
        capability = None
        for candidate in provider.capabilities():
            if not candidate.configured:
                continue
            try:
                validate_capability(request, candidate)
                if (
                    candidate.provider_symbol is not None
                    and candidate.provider_symbol != request.symbol
                ):
                    incompatible_peers.add(provider.name.upper())
                    continue
            except CapabilityError as error:
                if error.code is ProviderErrorCode.DATA_INCOMPATIBLE:
                    incompatible_peers.add(provider.name.upper())
                continue
            capability = candidate
            break
        if capability is None:
            continue
        if attempted_capability is not None and (
            capability.instrument != request.instrument
            or attempted_capability.instrument != request.instrument
            or not capability.methodology
            or capability.methodology != attempted_capability.methodology
        ):
            incompatible_peers.add(provider.name.upper())
            continue
        attempted_capability = capability
        try:
            delay = backoff(provider.name.upper(), request.feed) if backoff else None
            if delay:
                raise ProviderError(
                    ProviderErrorCode.RATE_LIMITED,
                    "Provider reported no remaining quota",
                    retry_after_seconds=delay,
                )
            expected_opens = tuple(
                sorted(
                    {
                        opening
                        for opening in capability.session_opens
                        if request.start <= opening < request.end
                    }
                )
            )
            calendar_verified = False
            # Provider-supplied openings are meaningful only when the
            # capability is explicitly tied to this exact instrument/venue.
            if capability.instrument == request.instrument and capability.session_opens:
                calendar_verified = True
            if (
                request.instrument.exchange == "XNYS"
                and request.instrument.timezone == "America/New_York"
                and request.interval is Interval.DAY
                and not expected_opens
            ):
                calendar = expected_xnys_daily_labels(request.start, request.end)
                expected_opens = calendar.opens
                calendar_verified = calendar.verified
            if calendar_verified:
                covered = (
                    _persisted_candle_opens(
                        request,
                        expected_opens,
                        provider.name,
                    )
                    if expected_opens
                    else set()
                )
                missing_opens = tuple(
                    opening for opening in expected_opens if opening not in covered
                )
                if missing_opens:
                    result = _fetch_session_gaps(provider, request, expected_opens, covered)
                else:
                    result = ProviderResult(
                        candles=(),
                        provenance=ProviderProvenance(
                            provider=provider.name,
                            provider_symbol=(capability.provider_symbol or request.symbol),
                            feed=request.feed,
                            adjustment=request.adjustment,
                        ),
                        request_count=0,
                    )
            else:
                result = provider.historical_bars(request)
            if not calendar_verified and not result.candles:
                raise ProviderError(
                    ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                    "Provider returned no bars for this unverified window",
                )
            provenance = result.provenance
            if (
                provenance.provider.upper() != provider.name.upper()
                or provenance.provider_symbol != (capability.provider_symbol or request.symbol)
                or provenance.feed != request.feed
                or provenance.adjustment != request.adjustment
            ):
                raise ProviderError(
                    ProviderErrorCode.DATA_INCOMPATIBLE, "Route provenance is incompatible"
                )
            route: dict[str, object] = {
                "provider": provider.name.upper(),
                "provider_symbol": provenance.provider_symbol,
                "provider_venue": request.venue,
                "currency": request.instrument.currency,
                "timezone": request.instrument.timezone,
                "feed": request.feed.value,
                "adjustment": request.adjustment.value,
                "entitlement": capability.entitlement,
                "methodology": capability.methodology,
                "freshness": "UNKNOWN" if result.request_count else "NOT_FETCHED",
                "delayed": provenance.delayed if result.request_count else None,
                "stale": None,
                "fetched_at": (
                    provenance.fetched_at.isoformat() if provenance.fetched_at else None
                ),
            }
            if fallback_decisions:
                route["fallback_decisions"] = fallback_decisions
            expected_open_set = set(expected_opens)
            actual_opens = {candle.open_time for candle in result.candles}
            coverage_known = calendar_verified
            missing_count = len(expected_open_set - covered - actual_opens) if coverage_known else 0
            session_coverage = "verified" if coverage_known else "unknown"
            route["session_coverage"] = session_coverage
            if not coverage_known:
                route["coverage_note"] = "provider supplied no verified session calendar"
            return FetchedMarketImport(result, route, missing_count, session_coverage)
        except ProviderError as error:
            last_error = error
            fallback_decisions.append(
                {"provider": provider.name.upper(), "error_code": error.code.value}
            )
            if error.code not in {
                ProviderErrorCode.PROVIDER_UNAVAILABLE,
                ProviderErrorCode.RATE_LIMITED,
                ProviderErrorCode.UNSUPPORTED_CAPABILITY,
            }:
                return MarketImportFailure(error.code.value, tuple(fallback_decisions))
    if last_error is not None:
        refusals = tuple(
            {"provider": provider, "error_code": ProviderErrorCode.DATA_INCOMPATIBLE.value}
            for provider in sorted(incompatible_peers)
        )
        return MarketImportFailure(
            last_error.code.value,
            tuple(fallback_decisions) + refusals,
            last_error.retry_after_seconds,
        )
    code = (
        ProviderErrorCode.DATA_INCOMPATIBLE
        if incompatible_peers
        else ProviderErrorCode.UNSUPPORTED_CAPABILITY
    )
    return MarketImportFailure(code.value)


def _persisted_candle_opens(
    request: DataRequest, expected_opens: tuple[datetime, ...], provider_name: str
) -> set[datetime]:
    """Return only candles already verified for this exact series identity."""
    from .models import Candle as CandleModel

    return set(
        CandleModel.objects.filter(
            instrument__ticker=request.instrument.ticker,
            instrument__exchange=request.instrument.exchange,
            instrument__instrument_type=request.instrument.instrument_type.value,
            instrument__currency=request.instrument.currency,
            instrument__timezone=request.instrument.timezone,
            provider__iexact=provider_name,
            provider_symbol=request.symbol,
            interval=request.interval.value,
            feed=request.feed.value,
            adjustment=request.adjustment.value,
            open_time__in=expected_opens,
            is_closed=True,
        ).values_list("open_time", flat=True)
    )


def _fetch_session_gaps(
    provider: MarketDataProvider,
    request: DataRequest,
    expected_opens: tuple[datetime, ...],
    covered: set[datetime],
) -> ProviderResult:
    """Fetch bounded runs of verified missing sessions, never covered opens."""
    interval_duration = {
        "5m": timedelta(minutes=5),
        "15m": timedelta(minutes=15),
        "1h": timedelta(hours=1),
        "1D": timedelta(days=1),
    }[request.interval.value]
    # Group consecutive *expected* openings, never bridge an already covered
    # candle. A weekend gap doesn't require two separate provider calls.
    runs: list[list[datetime]] = []
    current: list[datetime] = []
    for opening in expected_opens:
        if opening in covered:
            if current:
                runs.append(current)
                current = []
        else:
            current.append(opening)
    if current:
        runs.append(current)
    # A heavily fragmented import must not consume unbounded provider calls.
    if len(runs) > 30:
        raise ProviderError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "Import range is too fragmented"
        )
    candles: list[Candle] = []
    request_count = 0
    provenance = None
    remaining = request.limit
    for run in runs:
        opening = run[0]
        if remaining <= 0:
            break
        end = min(run[min(len(run), remaining) - 1] + interval_duration, request.end)
        if end <= opening:
            continue
        page = provider.historical_bars(
            replace(request, start=opening, end=end, limit=min(len(run), remaining))
        )
        candidate = page.provenance
        if (
            candidate.provider.upper() != provider.name.upper()
            or candidate.provider_symbol != request.symbol
            or candidate.feed is not request.feed
            or candidate.adjustment is not request.adjustment
            or (
                provenance is not None
                and (
                    candidate.adapter_version != provenance.adapter_version
                    or candidate.delayed != provenance.delayed
                )
            )
        ):
            raise ProviderError(
                ProviderErrorCode.DATA_INCOMPATIBLE,
                "Provider provenance changed within the requested series",
            )
        provenance = candidate
        request_count += page.request_count
        expected = set(run)
        page_candles = {
            candle.open_time: candle
            for candle in page.candles
            if (candle.open_time in expected and opening <= candle.open_time < end)
        }
        candles.extend(page_candles[key] for key in sorted(page_candles)[:remaining])
        remaining -= len(page_candles)
    if provenance is None:
        raise ProviderError(
            ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
            "no valid missing session range",
            provider=provider.name,
        )
    return ProviderResult(tuple(candles), provenance, request_count)


class _MarketImportState(BaseModel):
    """No provider responses, credentials or mutable job data in Flow state."""


class MarketImportFlow(Flow[_MarketImportState]):
    """Run one read-only external acquisition before transactional completion."""

    def __init__(self, request: DataRequest) -> None:
        super().__init__(initial_state=_MarketImportState())
        self._request = request
        self.outcome: FetchedMarketImport | MarketImportFailure | None = None

    @start()
    def market_import(self) -> None:
        self.outcome = _fetch(self._request)


async def fetch_market_import(
    request: DataRequest,
) -> FetchedMarketImport | MarketImportFailure:
    def kickoff() -> FetchedMarketImport | MarketImportFailure:
        try:
            flow = MarketImportFlow(request)
            flow.kickoff()
            return flow.outcome or MarketImportFailure("FLOW_STEP_FAILED")
        except Exception:
            return MarketImportFailure("FLOW_STEP_FAILED")

    # CrewAI startup/console hooks and the blocking SDK must not occupy the
    # Kafka event loop. A timed-out thread owns no durable side effects.
    return await asyncio.to_thread(kickoff)
