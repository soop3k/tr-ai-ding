"""Python-only CrewAI fetch step. The worker persists only fenced results."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from crewai.flow.flow import Flow, start
from pydantic import BaseModel

from .provider_port import (
    CapabilityError,
    DataRequest,
    MarketDataProvider,
    ProviderError,
    ProviderErrorCode,
    ProviderResult,
    Feed,
)
from .providers.alpaca import AlpacaStockHistoricalAdapter
from .providers.twelve_data import TwelveDataAdapter
from .twelve_capability import load_twelve_capability


MARKET_IMPORT_STEP = "market_import"


@dataclass(frozen=True, slots=True)
class FetchedMarketImport:
    result: ProviderResult
    route: dict[str, object]
    missing_count: int = 0


@dataclass(frozen=True, slots=True)
class MarketImportFailure:
    code: str


def _fetch(request: DataRequest) -> FetchedMarketImport | MarketImportFailure:
    # Construct and call the provider in the same thread. Neither this step nor
    # a late SDK response owns a database transaction or can write an effect.
    try:
        from django.conf import settings

        providers: list[MarketDataProvider] = []
        if request.feed in (Feed.IEX, Feed.SIP):
            providers.append(AlpacaStockHistoricalAdapter())
        if request.feed == Feed.TWELVE_DATA and settings.MARKET_DATA_PROVIDER_CONFIGURED.get(
            "TWELVE_DATA"
        ):
            providers.append(
                TwelveDataAdapter(
                    api_key=settings.MARKET_DATA_TWELVE_DATA_API_KEY,
                    verified=load_twelve_capability(request.instrument),
                )
            )
        return _fetch_with_providers(request, tuple(providers))
    except (CapabilityError, ProviderError) as error:
        return MarketImportFailure(error.code.value)
    except Exception:
        # Never pass provider exception objects or response bodies to CrewAI.
        return MarketImportFailure("FLOW_STEP_FAILED")


def _fetch_with_providers(
    request: DataRequest, providers: tuple[MarketDataProvider, ...]
) -> FetchedMarketImport | MarketImportFailure:
    """Use only explicitly compatible capabilities; transient failures may try peers."""
    last_error: ProviderError | None = None
    fallback_decisions: list[dict[str, str]] = []
    for provider in providers:
        capability = next(
            (
                candidate
                for candidate in provider.capabilities()
                if candidate.configured and candidate.supports(request)
            ),
            None,
        )
        if capability is None:
            continue
        try:
            result = provider.historical_bars(request)
            provenance = result.provenance
            if (
                provenance.provider.upper() != provider.name.upper()
                or provenance.provider_symbol
                != (capability.provider_symbol or request.instrument.ticker)
                or provenance.feed != request.feed
                or provenance.adjustment != request.adjustment
            ):
                return MarketImportFailure(ProviderErrorCode.DATA_INCOMPATIBLE.value)
            route: dict[str, object] = {
                "provider": provider.name.upper(),
                "provider_symbol": provenance.provider_symbol,
                "feed": request.feed.value,
                "adjustment": request.adjustment.value,
                "entitlement": capability.entitlement,
                "delayed": provenance.delayed,
                "stale": False,
                "fetched_at": (
                    provenance.fetched_at.isoformat() if provenance.fetched_at else None
                ),
            }
            if fallback_decisions:
                route["fallback_decisions"] = fallback_decisions
            expected_opens = {
                opening
                for opening in capability.session_opens
                if request.start <= opening < request.end
            }
            actual_opens = {candle.open_time for candle in result.candles}
            missing_count = len(expected_opens - actual_opens) if expected_opens else 0
            return FetchedMarketImport(result, route, missing_count)
        except ProviderError as error:
            last_error = error
            if error.code not in {
                ProviderErrorCode.PROVIDER_UNAVAILABLE,
                ProviderErrorCode.RATE_LIMITED,
            }:
                return MarketImportFailure(error.code.value)
            fallback_decisions.append(
                {"provider": provider.name.upper(), "error_code": error.code.value}
            )
    if last_error is not None:
        return MarketImportFailure(last_error.code.value)
    return MarketImportFailure(ProviderErrorCode.UNSUPPORTED_CAPABILITY.value)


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
