"""Python-only CrewAI fetch step. The worker persists only fenced results."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from crewai.flow.flow import Flow, start
from pydantic import BaseModel

from .provider_port import (
    CapabilityError,
    DataRequest,
    ProviderError,
    ProviderErrorCode,
    ProviderResult,
    validate_capability,
)
from .providers.alpaca import AlpacaStockHistoricalAdapter


MARKET_IMPORT_STEP = "market_import"


@dataclass(frozen=True, slots=True)
class FetchedMarketImport:
    result: ProviderResult
    route: dict[str, object]


@dataclass(frozen=True, slots=True)
class MarketImportFailure:
    code: str


def _fetch(request: DataRequest) -> FetchedMarketImport | MarketImportFailure:
    # Construct and call the provider in the same thread. Neither this step nor
    # a late SDK response owns a database transaction or can write an effect.
    try:
        provider = AlpacaStockHistoricalAdapter()
        capability = provider.capabilities()[0]
        if not capability.configured:
            return MarketImportFailure(ProviderErrorCode.AUTHENTICATION_FAILED.value)
        validate_capability(request, capability)
        result = provider.historical_bars(request)
        provenance = result.provenance
        if (
            provenance.provider.upper() != provider.name.upper()
            or provenance.provider_symbol != request.instrument.ticker
            or provenance.feed != request.feed
            or provenance.adjustment != request.adjustment
        ):
            return MarketImportFailure(ProviderErrorCode.DATA_INCOMPATIBLE.value)
        return FetchedMarketImport(
            result=result,
            route={
                "provider": provider.name.upper(),
                "provider_symbol": provenance.provider_symbol,
                "feed": request.feed.value,
                "adjustment": request.adjustment.value,
                "entitlement": capability.entitlement,
                "delayed": provenance.delayed,
                "stale": False,
                "fetched_at": provenance.fetched_at.isoformat() if provenance.fetched_at else None,
            },
        )
    except (CapabilityError, ProviderError) as error:
        return MarketImportFailure(error.code.value)
    except Exception:
        # Never pass provider exception objects or response bodies to CrewAI.
        return MarketImportFailure("FLOW_STEP_FAILED")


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
