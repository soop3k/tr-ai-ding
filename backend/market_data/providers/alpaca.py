"""Alpaca Market Data API adapter for canonical stock bars.

The SDK is deliberately kept behind this module.  In particular, this adapter
does not import or construct any Alpaca brokerage client.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import os
from time import monotonic
from typing import Any, Callable
from zoneinfo import ZoneInfo

from market_data.provider_admission import provider_request_slot
from market_data.provider_port import (
    Adjustment,
    CapabilityError,
    Candle,
    DataRequest,
    Feed,
    InstrumentType,
    Interval,
    MarketDataProvider,
    ProviderCapability,
    ProviderError,
    ProviderErrorCode,
    ProviderProvenance,
    ProviderResult,
    QuoteProvider,
    QuoteSnapshot,
    parse_retry_after,
    validate_capability,
)


_INTERVAL_TIMEFRAMES = {
    Interval.MINUTE_5: ("Minute", 5),
    Interval.MINUTE_15: ("Minute", 15),
    Interval.HOUR_1: ("Hour", 1),
    Interval.DAY: ("Day", 1),
}
# Documented account-wide stock market-data floor, not listing coverage:
# https://docs.alpaca.markets/us/docs/about-market-data-api
_STOCK_HISTORY_FLOOR = datetime(2016, 1, 1, tzinfo=timezone.utc)
_HTTP_TIMEOUT_SECONDS = 10.0
_HTTP_BATCH_DEADLINE_SECONDS = 60.0
_SUPPORTED_ADJUSTMENTS = (Adjustment.RAW, Adjustment.SPLIT, Adjustment.DIVIDEND, Adjustment.ALL)


class AlpacaStockHistoricalAdapter(MarketDataProvider, QuoteProvider):
    """Fetch and normalize one bounded Alpaca historical-bars request."""

    name = "alpaca"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        api_secret: str | None = None,
        feed: Feed | str | None = None,
        client: Any | None = None,
        request_factory: Callable[..., Any] | None = None,
        max_pages: int = 1_000,
        sip_entitlement_verified: bool = False,
    ) -> None:
        self._api_key = (
            api_key if api_key is not None else os.getenv("APCA_API_KEY_ID", "")
        ).strip()
        self._api_secret = (
            api_secret if api_secret is not None else os.getenv("APCA_API_SECRET_KEY", "")
        ).strip()
        self._feed = (
            feed
            if isinstance(feed, Feed)
            else Feed(
                (str(feed) if feed is not None else os.getenv("ALPACA_DATA_FEED", "iex"))
                .strip()
                .lower()
            )
        )
        if max_pages < 1:
            raise ValueError("max_pages must be positive")
        self._client = client
        self._request_factory = request_factory
        self._max_pages = max_pages
        # A configured SIP feed is only a request, never proof of entitlement.
        # The source-test flow may bypass this check for its live verification
        # probe; normal routing requires a recent successful persisted probe.
        self._sip_probe = sip_entitlement_verified
        self._transport_deadline = 0.0

    def capabilities(self) -> tuple[ProviderCapability, ...]:
        sip_available = self._feed is Feed.SIP and (
            self._sip_probe or self._sip_entitlement_is_verified()
        )
        return (
            ProviderCapability(
                provider=self.name,
                instruments=(InstrumentType.STOCK, InstrumentType.ETF, InstrumentType.US_EQUITY),
                intervals=tuple(_INTERVAL_TIMEFRAMES),
                feeds=(Feed.IEX, Feed.SIP) if sip_available else (Feed.IEX,),
                adjustments=_SUPPORTED_ADJUSTMENTS,
                coverage_start=_STOCK_HISTORY_FLOOR,
                methodology="ALPACA_STOCK_BARS_V1",
                configured=bool(self._api_key and self._api_secret) or self._client is not None,
                entitlement=(
                    "validated SIP entitlement" if sip_available else "IEX; SIP unverified"
                ),
            ),
        )

    @staticmethod
    def _sip_entitlement_is_verified() -> bool:
        """Use only a recent successful SIP source test as entitlement evidence."""
        try:
            from datetime import timedelta

            from django.utils import timezone

            from market_data.models import SourceStatus

            status = SourceStatus.objects.filter(
                provider="ALPACA",
                market="US",
                feed=Feed.SIP.value,
                status=SourceStatus.Status.UP,
                capabilities__latest_quote_entitlement_verified=True,
                checked_at__gte=timezone.now() - timedelta(minutes=15),
            ).exists()
            return status
        except Exception:
            # Missing database/configuration cannot establish entitlement.
            return False

    def historical_bars(self, request: DataRequest) -> ProviderResult:
        capability = self.capabilities()[0]
        if request.feed != self._feed:
            raise ProviderError(
                ProviderErrorCode.DATA_INCOMPATIBLE,
                "request feed does not match configured Alpaca feed",
                provider=self.name,
            )
        if request.adjustment not in _SUPPORTED_ADJUSTMENTS:
            raise ProviderError(
                ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                "Alpaca adjustment is unsupported",
                provider=self.name,
            )
        try:
            validate_capability(request, capability)
        except CapabilityError as exc:
            raise ProviderError(exc.code, str(exc), provider=self.name) from exc

        self._transport_deadline = monotonic() + _HTTP_BATCH_DEADLINE_SECONDS
        client = self._get_client()
        page_token: str | None = None
        candles: list[Candle] = []
        request_count = 0
        seen_tokens: set[str] = set()
        for _ in range(self._max_pages):
            try:
                response = client.get_stock_bars(self._make_request(request, page_token))
            except Exception as exc:  # SDK has several version-specific exception classes.
                raise self._translate_error(exc) from exc
            request_count += 1
            page_candles = self._normalize_response(response, request)
            candles.extend(page_candles)
            if len(candles) >= request.limit:
                candles = candles[: request.limit]
                page_token = None
                break
            next_token = self._page_token(response)
            if not next_token:
                page_token = None
                break
            if next_token in seen_tokens:
                raise ProviderError(
                    ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                    "Alpaca pagination repeated a page token",
                    provider=self.name,
                )
            seen_tokens.add(next_token)
            page_token = next_token
        else:
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "Alpaca pagination exceeded the page limit",
                provider=self.name,
            )
        candles.sort(key=lambda candle: candle.open_time)
        return ProviderResult(
            candles=tuple(candles),
            provenance=ProviderProvenance(
                provider=self.name,
                provider_symbol=request.symbol,
                feed=request.feed,
                adjustment=request.adjustment,
                delayed=True,
                adapter_version="alpaca-py-0.45.0",
                fetched_at=datetime.now(timezone.utc),
            ),
            request_count=request_count,
        )

    def quote(self, *, symbol: str, venue: str = "") -> QuoteSnapshot:
        """Read Alpaca's latest quote on the configured feed, without fallback."""
        if not symbol or symbol != symbol.strip().upper():
            raise ProviderError(
                ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                "quote symbol is not canonical",
                provider=self.name,
            )
        if self._feed is Feed.SIP and not (self._sip_probe or self._sip_entitlement_is_verified()):
            raise ProviderError(
                ProviderErrorCode.UNSUPPORTED_CAPABILITY,
                "SIP entitlement is unverified",
                provider=self.name,
            )
        self._transport_deadline = monotonic() + _HTTP_TIMEOUT_SECONDS
        client = self._get_client()
        try:
            from alpaca.data.enums import DataFeed
            from alpaca.data.requests import StockLatestQuoteRequest

            request = StockLatestQuoteRequest(
                symbol_or_symbols=symbol,
                feed=getattr(DataFeed, self._feed.name),
            )
            response = client.get_stock_latest_quote(request)
        except Exception as exc:
            raise self._translate_error(exc) from exc
        if not isinstance(response, dict) or symbol not in response:
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "Alpaca latest quote omitted the requested symbol",
                provider=self.name,
            )
        raw = response[symbol]
        try:
            timestamp = self._utc(getattr(raw, "timestamp"))
            bid = self._decimal(getattr(raw, "bid_price"))
            ask_raw = getattr(raw, "ask_price")
            ask = self._decimal(ask_raw) if ask_raw is not None else None
        except (AttributeError, TypeError, ValueError, InvalidOperation) as exc:
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "Alpaca latest quote is malformed",
                provider=self.name,
            ) from exc
        if not bid.is_finite() or (ask is not None and not ask.is_finite()):
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "Alpaca latest quote contains a non-finite value",
                provider=self.name,
            )
        price = (bid + ask) / 2 if bid > 0 and ask is not None and ask > 0 else None
        return QuoteSnapshot(
            provider="ALPACA",
            symbol=symbol,
            currency="USD",
            as_of=timestamp,
            price=price,
            bid=bid if bid > 0 else None,
            ask=ask if ask is not None and ask > 0 else None,
            feed=self._feed,
            delayed=None,
        )

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self._api_key or not self._api_secret:
            raise ProviderError(
                ProviderErrorCode.AUTHENTICATION_FAILED,
                "Alpaca credentials are not configured",
                provider=self.name,
            )
        try:
            from alpaca.data.historical import StockHistoricalDataClient

            adapter = self

            class BoundedStockHistoricalDataClient(StockHistoricalDataClient):
                # The approved SDK exposes no timeout on the historical client.
                # Apply the deadline at its HTTP hook, including SDK pagination.
                def _one_request(
                    self, method: str, url: str, opts: dict[str, Any], retry: int
                ) -> Any:
                    remaining = adapter._transport_deadline - monotonic()
                    if remaining <= 0:
                        raise TimeoutError("Alpaca acquisition deadline exceeded")
                    options = {**opts, "timeout": min(_HTTP_TIMEOUT_SECONDS, remaining)}
                    # The durable registry owns retries, including HTTP 429.
                    with provider_request_slot("ALPACA"):
                        return super()._one_request(method, url, options, retry=0)

            self._client = BoundedStockHistoricalDataClient(self._api_key, self._api_secret)
            return self._client
        except Exception as exc:
            raise self._translate_error(exc) from exc

    def _make_request(self, request: DataRequest, page_token: str | None) -> Any:
        if self._request_factory is not None:
            return self._request_factory(request, page_token)
        from alpaca.data.enums import Adjustment as AlpacaAdjustment
        from alpaca.data.enums import DataFeed
        from alpaca.data.requests import StockBarsRequest
        from alpaca.data.timeframe import TimeFrame, TimeFrameUnit

        unit_name, amount = _INTERVAL_TIMEFRAMES[request.interval]
        timeframe = TimeFrame(amount, getattr(TimeFrameUnit, unit_name))
        fields = dict(
            symbol_or_symbols=request.symbol,
            timeframe=timeframe,
            start=request.start,
            end=request.end,
            feed=getattr(DataFeed, request.feed.name),
            adjustment=getattr(AlpacaAdjustment, request.adjustment.name),
            limit=request.limit,
            sort="asc",
        )
        # alpaca-py paginates internally; older/fake clients may expose the
        # token on the request model instead.
        if page_token is not None and "page_token" in getattr(StockBarsRequest, "model_fields", {}):
            fields["page_token"] = page_token
        return StockBarsRequest(**fields)

    def _normalize_response(self, response: Any, request: DataRequest) -> list[Candle]:
        data = getattr(response, "data", response)
        if not isinstance(data, dict):
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "Alpaca bars payload is malformed",
                provider=self.name,
            )
        bars = data.get(request.symbol)
        if not data:
            return []
        if not isinstance(bars, (list, tuple)):
            raise ProviderError(
                ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                "Alpaca bars payload is missing the requested symbol",
                provider=self.name,
            )
        duration = self._duration(request.interval)
        now = datetime.now(timezone.utc)
        result: list[Candle] = []
        for bar in bars:
            try:
                open_time = self._utc(getattr(bar, "timestamp"))
                if not request.start <= open_time < request.end:
                    continue
                values = [
                    self._decimal(getattr(bar, field)) for field in ("open", "high", "low", "close")
                ]
                volume = (
                    self._decimal(getattr(bar, "volume"))
                    if hasattr(bar, "volume") and getattr(bar, "volume") is not None
                    else None
                )
            except (AttributeError, TypeError, ValueError, InvalidOperation) as exc:
                raise ProviderError(
                    ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                    "Alpaca bar payload is malformed",
                    provider=self.name,
                ) from exc
            if (
                min(values) <= 0
                or values[2] > min(values[0], values[3])
                or values[1] < max(values[0], values[3], values[2])
                or (volume is not None and volume < 0)
                or open_time > now
            ):
                raise ProviderError(
                    ProviderErrorCode.INVALID_PROVIDER_RESPONSE,
                    "Alpaca bar contains invalid values or timestamp",
                    provider=self.name,
                )
            if request.interval is Interval.DAY:
                # The provider labels daily bars in exchange-local time;
                # a day spanning a DST change is not always 24 UTC hours.
                local = open_time.astimezone(ZoneInfo("America/New_York"))
                close_time = (local + duration).astimezone(timezone.utc)
            else:
                close_time = open_time + duration
            closed = close_time <= now
            result.append(
                Candle(
                    open_time,
                    close_time,
                    values[0],
                    values[1],
                    values[2],
                    values[3],
                    volume=volume,
                    is_closed=closed,
                    quality_flags=() if closed else ("OPEN_CANDLE",),
                )
            )
        return result

    @staticmethod
    def _duration(interval: Interval) -> timedelta:
        return {
            Interval.MINUTE_5: timedelta(minutes=5),
            Interval.MINUTE_15: timedelta(minutes=15),
            Interval.HOUR_1: timedelta(hours=1),
            Interval.DAY: timedelta(days=1),
        }[interval]

    @staticmethod
    def _utc(value: Any) -> datetime:
        parsed = (
            value
            if isinstance(value, datetime)
            else datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        )
        if parsed.tzinfo is None:
            raise ValueError("bar timestamp is not timezone-aware")
        return parsed.astimezone(timezone.utc)

    @staticmethod
    def _decimal(value: Any) -> Decimal:
        decimal = Decimal(str(value))
        if not decimal.is_finite():
            raise InvalidOperation
        return decimal

    @staticmethod
    def _page_token(response: Any) -> str | None:
        token = getattr(response, "next_page_token", None)
        return str(token) if token else None

    @staticmethod
    def _translate_error(error: BaseException) -> ProviderError:
        if isinstance(error, ProviderError):
            return error
        status = getattr(error, "status_code", None) or getattr(
            getattr(error, "response", None), "status_code", None
        )
        if status in (401, 403):
            code = ProviderErrorCode.AUTHENTICATION_FAILED
        elif status == 429:
            code = ProviderErrorCode.RATE_LIMITED
        elif status is not None and status >= 500:
            code = ProviderErrorCode.PROVIDER_UNAVAILABLE
        elif isinstance(error, (TimeoutError,)) or "timeout" in type(error).__name__.lower():
            code = ProviderErrorCode.PROVIDER_UNAVAILABLE
        else:
            code = ProviderErrorCode.PROVIDER_UNAVAILABLE
        retry_after = getattr(error, "retry_after_seconds", None)
        if retry_after is None and status == 429:
            retry_after = getattr(getattr(error, "response", None), "headers", {}).get(
                "Retry-After"
            )
        return ProviderError(
            code=code,
            message="Alpaca request did not return usable data.",
            provider="alpaca",
            retry_after_seconds=parse_retry_after(retry_after),
        )


__all__ = ["AlpacaStockHistoricalAdapter"]
