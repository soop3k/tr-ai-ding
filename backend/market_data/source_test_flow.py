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
from .providers.twelve_data import TwelveDataAdapter
from .service import observed_quota_backoff
from .twelve_capability import PROBE_MIC, PROBE_SYMBOL

SOURCE_TEST_STEP = "source_test"


@dataclass(frozen=True, slots=True)
class SourceTestObservation:
    feed: Feed
    checked_at: datetime
    latency_ms: int
    error_code: str | None
    provider: str = "ALPACA"
    coverage_start: datetime | None = None
    coverage_end: datetime | None = None
    observed_daily_opens: tuple[datetime, ...] = ()
    latest_quote_entitlement_verified: bool = False
    retry_after_seconds: int | None = None
    quota_remaining: int | None = None
    probe_performed: bool = True

    def capability(self) -> dict[str, object]:
        if self.latest_quote_entitlement_verified and self.error_code is None:
            return {"latest_quote_entitlement_verified": True}
        if not self.coverage_start or not self.coverage_end or self.error_code is not None:
            return {}
        return {
            "provider_venue": PROBE_MIC,
            "coverage_start": self.coverage_start.isoformat(),
            "coverage_end": self.coverage_end.isoformat(),
            "observed_daily_opens": [value.isoformat() for value in self.observed_daily_opens],
        }

    def payload(self) -> dict[str, object]:
        return {
            "provider": self.provider,
            "market": "US",
            "feed": self.feed.value,
            "provider_symbol": PROBE_SYMBOL,
            "interval": Interval.DAY.value if self.feed != Feed.SIP else None,
            "adjustment": Adjustment.RAW.value,
            "checked_at": self.checked_at.isoformat(),
            "latency_ms": self.latency_ms,
            **self.capability(),
        }


def _probe(feed: Feed) -> SourceTestObservation:
    started = monotonic()
    now = datetime.now(timezone.utc)
    end = now - timedelta(days=1)
    error_code: str | None = None
    provider = "TWELVE_DATA" if feed == Feed.TWELVE_DATA else "ALPACA"
    start = end - timedelta(days=14)
    observed: tuple[datetime, ...] = ()
    sip_verified = False
    retry_after_seconds: int | None = None
    quota_remaining: int | None = None
    if not settings.MARKET_DATA_PROVIDER_CONFIGURED[provider]:
        error_code = "PROVIDER_NOT_CONFIGURED"
    elif provider == "ALPACA" and feed != settings.MARKET_DATA_ALPACA_FEED:
        error_code = ProviderErrorCode.DATA_INCOMPATIBLE.value
    elif delay := observed_quota_backoff(provider, feed):
        return SourceTestObservation(
            feed,
            datetime.now(timezone.utc),
            int((monotonic() - started) * 1000),
            ProviderErrorCode.RATE_LIMITED.value,
            provider=provider,
            retry_after_seconds=delay,
            quota_remaining=0,
            probe_performed=False,
        )
    else:
        try:
            if feed is Feed.SIP:
                # Aged SIP bars can be accessible without the live entitlement.
                # Only this specific authenticated latest-quote operation verifies it.
                quote = AlpacaStockHistoricalAdapter(
                    api_key=settings.MARKET_DATA_ALPACA_API_KEY,
                    api_secret=settings.MARKET_DATA_ALPACA_API_SECRET,
                    feed=Feed.SIP,
                    sip_entitlement_verified=True,
                ).quote(symbol=PROBE_SYMBOL)
                sip_verified = (
                    quote.provider.upper() == provider
                    and quote.feed is Feed.SIP
                    and quote.symbol == PROBE_SYMBOL
                    and quote.currency == "USD"
                    and quote.as_of is not None
                    and quote.as_of <= datetime.now(timezone.utc)
                    and any(value is not None for value in (quote.price, quote.bid, quote.ask))
                )
                if not sip_verified:
                    error_code = ProviderErrorCode.INVALID_PROVIDER_RESPONSE.value
            else:
                observed, quota_remaining = _probe_historical(feed, start, end)
        except ProviderError as error:
            error_code = error.code.value
            retry_after_seconds = error.retry_after_seconds
        except Exception:
            # Do not let SDK exception strings or traceback details reach CrewAI.
            error_code = "FLOW_STEP_FAILED"

    return SourceTestObservation(
        feed,
        datetime.now(timezone.utc),
        int((monotonic() - started) * 1000),
        error_code,
        provider=provider,
        coverage_start=min(observed) if observed else None,
        coverage_end=min(end, max(observed) + timedelta(days=1)) if observed else None,
        observed_daily_opens=observed,
        latest_quote_entitlement_verified=sip_verified,
        retry_after_seconds=retry_after_seconds,
        quota_remaining=quota_remaining,
    )


def _probe_historical(
    feed: Feed, start: datetime, end: datetime
) -> tuple[tuple[datetime, ...], int | None]:
    provider = "TWELVE_DATA" if feed == Feed.TWELVE_DATA else "ALPACA"
    adapter = (
        TwelveDataAdapter(api_key=settings.MARKET_DATA_TWELVE_DATA_API_KEY)
        if provider == "TWELVE_DATA"
        else AlpacaStockHistoricalAdapter(
            api_key=settings.MARKET_DATA_ALPACA_API_KEY,
            api_secret=settings.MARKET_DATA_ALPACA_API_SECRET,
            feed=feed,
            max_pages=1,
        )
    )
    request = DataRequest(
        Instrument(
            PROBE_SYMBOL, PROBE_MIC if provider == "TWELVE_DATA" else "XNAS", InstrumentType.STOCK
        ),
        Interval.DAY,
        start,
        end,
        feed,
        Adjustment.RAW,
        limit=14 if provider == "TWELVE_DATA" else 1,
    )
    result = adapter.historical_bars(request)
    provenance = result.provenance
    if (
        not result.candles
        or (provider == "ALPACA" and len(result.candles) != 1)
        or provenance.provider.upper() != provider
        or provenance.provider_symbol != PROBE_SYMBOL
        or provenance.feed != feed
        or provenance.adjustment != Adjustment.RAW
        or any(not request.start <= value.open_time < request.end for value in result.candles)
    ):
        raise ProviderError(
            ProviderErrorCode.INVALID_PROVIDER_RESPONSE, "Source probe returned invalid bars"
        )
    if isinstance(adapter, TwelveDataAdapter):
        return tuple(value.open_time for value in result.candles), adapter.quota_remaining
    return (), None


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
    if not isinstance(feed, str):
        raise ValueError("unsupported source")
    parsed = Feed(feed)
    if payload.get("provider") != ("TWELVE_DATA" if parsed == Feed.TWELVE_DATA else "ALPACA"):
        raise ValueError("unsupported source")
    return parsed


def persist_source_observation(observation: SourceTestObservation) -> None:
    """Called under the registry's fenced attempt transaction."""
    # A locally suppressed probe must not replace real provider evidence
    # or extend the vendor's original quota-reset time by rounding again.
    if not observation.probe_performed:
        return
    row, _ = SourceStatus.objects.select_for_update().get_or_create(
        provider=observation.provider, market="US", feed=observation.feed.value
    )
    if row.checked_at is not None and row.checked_at >= observation.checked_at:
        return
    status = (
        SourceStatus.Status.UP
        if observation.error_code is None
        else SourceStatus.Status.NOT_CONFIGURED
        if observation.error_code == "PROVIDER_NOT_CONFIGURED"
        else SourceStatus.Status.DEGRADED
        if observation.error_code
        in {ProviderErrorCode.RATE_LIMITED.value, ProviderErrorCode.UNSUPPORTED_CAPABILITY.value}
        else SourceStatus.Status.DOWN
    )
    SourceStatus.objects.filter(pk=row.pk).update(
        checked_at=observation.checked_at,
        latency_ms=observation.latency_ms,
        error_code=observation.error_code,
        error_message=None,
        capabilities=observation.capability(),
        quota_remaining=(
            0
            if observation.error_code == ProviderErrorCode.RATE_LIMITED.value
            else observation.quota_remaining
        ),
        quota_reset_at=(
            observation.checked_at + timedelta(seconds=observation.retry_after_seconds)
            if observation.retry_after_seconds is not None
            else None
        ),
        freshness=(
            "HISTORICAL"
            if observation.error_code is None and observation.feed is not Feed.SIP
            else None
        ),
        status=status,
    )
