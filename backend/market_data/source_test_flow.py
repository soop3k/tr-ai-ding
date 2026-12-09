"""One bounded market-data probe; only the fenced worker persists its outcome."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from time import monotonic

from crewai.flow.flow import Flow, start
from django.conf import settings
from pydantic import BaseModel

from .models import SourceStatus
from .provider_port import (
    Adjustment,
    DataRequest,
    Feed,
    Instrument,
    InstrumentType,
    Interval,
    ProviderError,
    ProviderErrorCode,
)
from .providers.alpaca import AlpacaStockHistoricalAdapter

SOURCE_TEST_STEP = "source_test"
# A fixed probe limits cost and proves only this historical capability.
PROBE_SYMBOL = "AAPL"


@dataclass(frozen=True, slots=True)
class SourceTestObservation:
    feed: Feed
    checked_at: datetime
    latency_ms: int
    error_code: str | None

    def payload(self) -> dict[str, object]:
        return {
            "provider": "ALPACA",
            "market": "US",
            "feed": self.feed.value,
            "provider_symbol": PROBE_SYMBOL,
            "interval": Interval.DAY.value,
            "adjustment": Adjustment.RAW.value,
            "checked_at": self.checked_at.isoformat(),
            "latency_ms": self.latency_ms,
        }


def _probe(feed: Feed) -> SourceTestObservation:
    started = monotonic()
    now = datetime.now(timezone.utc)
    end = now - timedelta(days=1)
    error_code: str | None = None
    if not settings.MARKET_DATA_PROVIDER_CONFIGURED["ALPACA"]:
        error_code = "PROVIDER_NOT_CONFIGURED"
    elif feed != settings.MARKET_DATA_ALPACA_FEED:
        error_code = ProviderErrorCode.DATA_INCOMPATIBLE.value
    else:
        try:
            adapter = AlpacaStockHistoricalAdapter(
                api_key=settings.MARKET_DATA_ALPACA_API_KEY,
                api_secret=settings.MARKET_DATA_ALPACA_API_SECRET,
                feed=feed,
                max_pages=1,
            )
            request = DataRequest(
                Instrument(PROBE_SYMBOL, "XNAS", InstrumentType.STOCK),
                Interval.DAY,
                end - timedelta(days=14),
                end,
                feed,
                Adjustment.RAW,
                limit=1,
            )
            result = adapter.historical_bars(request)
            provenance = result.provenance
            if (
                len(result.candles) != 1
                or provenance.provider.upper() != "ALPACA"
                or provenance.provider_symbol != PROBE_SYMBOL
                or provenance.feed != feed
                or provenance.adjustment != Adjustment.RAW
                or not request.start <= result.candles[0].open_time < request.end
            ):
                error_code = ProviderErrorCode.INVALID_PROVIDER_RESPONSE.value
        except ProviderError as error:
            error_code = error.code.value
        except Exception:
            # Do not let SDK exception strings or traceback details reach CrewAI.
            error_code = "FLOW_STEP_FAILED"

    return SourceTestObservation(
        feed, datetime.now(timezone.utc), int((monotonic() - started) * 1000), error_code
    )


class _SourceTestState(BaseModel):
    pass


class SourceTestFlow(Flow[_SourceTestState]):
    def __init__(self, feed: Feed) -> None:
        super().__init__(initial_state=_SourceTestState())
        self._feed = feed
        self.observation: SourceTestObservation | None = None

    @start()
    def source_test(self) -> None:
        self.observation = _probe(self._feed)


async def execute_source_test(feed: Feed) -> SourceTestObservation | None:
    def kickoff() -> SourceTestObservation | None:
        try:
            flow = SourceTestFlow(feed)
            flow.kickoff()
            return flow.observation
        except Exception:
            return None

    return await asyncio.to_thread(kickoff)


def load_source_test_feed(payload: dict[str, object]) -> Feed:
    feed = payload.get("feed")
    if payload.get("provider") != "ALPACA" or not isinstance(feed, str):
        raise ValueError("unsupported source")
    return Feed(feed)


def persist_source_observation(observation: SourceTestObservation) -> None:
    """Called under the registry's fenced attempt transaction."""
    row, _ = SourceStatus.objects.select_for_update().get_or_create(
        provider="ALPACA", market="US", feed=observation.feed.value
    )
    if row.checked_at is not None and row.checked_at >= observation.checked_at:
        return
    status = (
        SourceStatus.Status.UP
        if observation.error_code is None
        else SourceStatus.Status.NOT_CONFIGURED
        if observation.error_code == "PROVIDER_NOT_CONFIGURED"
        else SourceStatus.Status.DEGRADED
        if observation.error_code == ProviderErrorCode.RATE_LIMITED.value
        else SourceStatus.Status.DOWN
    )
    SourceStatus.objects.filter(pk=row.pk).update(
        checked_at=observation.checked_at,
        latency_ms=observation.latency_ms,
        error_code=observation.error_code,
        error_message=None,
        status=status,
    )
