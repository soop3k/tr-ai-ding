"""Typed, provider-neutral contracts for normalized market data.

Provider adapters depend on this module; the domain and persistence layers do not
need to know about an SDK's request/response classes or exception hierarchy.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from enum import StrEnum
import re
from typing import Protocol

MAX_RANGE = timedelta(days=366)
MAX_CANDLES = 10_000
MAX_SYMBOL_LENGTH = 32
_MAX_ERROR_MESSAGE = 256
_SYMBOL = re.compile(r"^[A-Z0-9][A-Z0-9._/-]{0,31}$")


class InstrumentType(StrEnum):
    STOCK = "STOCK"
    ETF = "ETF"
    US_EQUITY = "US_EQUITY"


class Interval(StrEnum):
    MINUTE_5 = "5m"
    MINUTE_15 = "15m"
    HOUR_1 = "1h"
    DAY = "1D"


class Feed(StrEnum):
    IEX = "iex"
    SIP = "sip"
    TWELVE_DATA = "twelve_data"


class Adjustment(StrEnum):
    RAW = "raw"
    ADJUSTED = "adjusted"
    SPLIT = "split"
    DIVIDEND = "dividend"
    ALL = "all"


class ProviderErrorCode(StrEnum):
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    RATE_LIMITED = "RATE_LIMITED"
    AUTHENTICATION_FAILED = "AUTHENTICATION_FAILED"
    UNSUPPORTED_CAPABILITY = "UNSUPPORTED_CAPABILITY"
    DATA_INCOMPATIBLE = "DATA_INCOMPATIBLE"
    INVALID_PROVIDER_RESPONSE = "INVALID_PROVIDER_RESPONSE"


class Instrument:
    """Canonical instrument identity used by all provider adapters."""

    __slots__ = ("ticker", "exchange", "instrument_type", "currency", "timezone")

    def __init__(
        self,
        ticker: str,
        exchange: str,
        instrument_type: InstrumentType,
        currency: str = "USD",
        timezone_name: str = "America/New_York",
    ) -> None:
        ticker = ticker.strip().upper()
        exchange = exchange.strip().upper()
        currency = currency.strip().upper()
        if not _SYMBOL.fullmatch(ticker):
            raise ValueError("ticker must be 1-32 uppercase symbols")
        if not re.fullmatch(r"[A-Z0-9]{2,8}", exchange):
            raise ValueError("exchange must be a bounded MIC-like code")
        if not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError("currency must be an ISO-like three-letter code")
        if not isinstance(instrument_type, InstrumentType):
            raise ValueError("instrument_type is unsupported")
        if not timezone_name or len(timezone_name) > 64:
            raise ValueError("timezone is bounded")
        self.ticker, self.exchange = ticker, exchange
        self.instrument_type, self.currency, self.timezone = (
            instrument_type,
            currency,
            timezone_name,
        )

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Instrument) and tuple(self) == tuple(other)

    def __hash__(self) -> int:
        return hash(tuple(self))

    def __iter__(self) -> Iterator[str]:
        yield self.ticker
        yield self.exchange
        yield self.instrument_type
        yield self.currency
        yield self.timezone


@dataclass(frozen=True, slots=True)
class DataRequest:
    instrument: Instrument
    interval: Interval
    start: datetime
    end: datetime
    feed: Feed
    adjustment: Adjustment
    limit: int = MAX_CANDLES
    provider_symbol: str | None = None
    provider_venue: str | None = None

    @property
    def symbol(self) -> str:
        return self.provider_symbol or self.instrument.ticker

    @property
    def venue(self) -> str:
        return self.provider_venue or self.instrument.exchange

    def __post_init__(self) -> None:
        if not isinstance(self.interval, Interval):
            raise ValueError("interval is unsupported")
        if not isinstance(self.feed, Feed) or not isinstance(self.adjustment, Adjustment):
            raise ValueError("feed and adjustment are unsupported")
        if self.start.tzinfo is None or self.end.tzinfo is None:
            raise ValueError("start and end must be UTC-aware")
        if self.start.utcoffset() != timedelta(0) or self.end.utcoffset() != timedelta(0):
            raise ValueError("start and end must be UTC")
        if self.start >= self.end:
            raise ValueError("start must be before end")
        if self.end - self.start > MAX_RANGE:
            raise ValueError("maximum range is 366 days")
        if self.provider_symbol is not None and not _SYMBOL.fullmatch(self.provider_symbol):
            raise ValueError("provider_symbol is not canonical")
        if self.provider_venue is not None and not re.fullmatch(
            r"[A-Z0-9]{2,8}", self.provider_venue
        ):
            raise ValueError("provider_venue is not canonical")
        if not 1 <= self.limit <= MAX_CANDLES:
            raise ValueError(f"limit must be between 1 and {MAX_CANDLES}")


@dataclass(frozen=True, slots=True)
class ProviderCapability:
    provider: str
    instruments: tuple[InstrumentType, ...] = ()
    intervals: tuple[Interval, ...] = ()
    feeds: tuple[Feed, ...] = ()
    adjustments: tuple[Adjustment, ...] = ()
    configured: bool = True
    entitlement: str | None = None
    provider_symbol: str | None = None
    instrument: Instrument | None = None
    coverage_start: datetime | None = None
    coverage_end: datetime | None = None
    session_opens: tuple[datetime, ...] = ()
    methodology: str | None = None

    def supports(self, request: DataRequest) -> bool:
        return (
            self.configured
            and request.instrument.instrument_type in self.instruments
            and request.interval in self.intervals
            and request.feed in self.feeds
            and request.adjustment in self.adjustments
            and (self.instrument is None or self.instrument == request.instrument)
            and (self.coverage_start is None or self.coverage_start <= request.start)
            and (self.coverage_end is None or self.coverage_end >= request.end)
        )


class CapabilityError(ValueError):
    def __init__(self, code: ProviderErrorCode, message: str) -> None:
        self.code = code
        super().__init__(message)


def validate_capability(request: DataRequest, capability: ProviderCapability) -> None:
    """Reject unknown capabilities and semantic feed/adjustment mismatches."""
    if not capability.configured:
        raise CapabilityError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "provider is not configured"
        )
    if (
        request.instrument.instrument_type not in capability.instruments
        or request.interval not in capability.intervals
    ):
        raise CapabilityError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "instrument or interval is unsupported"
        )
    if request.feed not in capability.feeds or request.adjustment not in capability.adjustments:
        raise CapabilityError(
            ProviderErrorCode.DATA_INCOMPATIBLE, "feed or adjustment is incompatible"
        )
    if not capability.supports(request):
        raise CapabilityError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "instrument identity or range is not verified"
        )


@dataclass(frozen=True, slots=True)
class ProviderProvenance:
    provider: str
    provider_symbol: str
    feed: Feed
    adjustment: Adjustment
    delayed: bool = True
    adapter_version: str = "unknown"
    fetched_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class QuoteSnapshot:
    """Normalized quote observation; price semantics remain explicit."""

    provider: str
    symbol: str
    currency: str
    as_of: datetime | None
    price: Decimal | None
    feed: Feed
    bid: Decimal | None = None
    ask: Decimal | None = None
    delayed: bool | None = None
    exchange: str = ""


@dataclass(frozen=True, slots=True)
class FundamentalsSnapshot:
    provider: str
    symbol: str
    currency: str
    as_of: datetime | None
    values: dict[str, Decimal | str | None]
    units: dict[str, str]
    feed: Feed
    exchange: str = ""
    unsupported_fields: tuple[str, ...] = ()
    field_provenance: dict[str, tuple[str, datetime | None]] = field(default_factory=dict)


class QuoteProvider(Protocol):
    """Typed optional quote capability, independent of historical-bar support."""

    def quote(self, *, symbol: str, venue: str = "") -> QuoteSnapshot: ...


class FundamentalsProvider(Protocol):
    """Typed optional fundamental snapshot capability."""

    def fundamentals(
        self, *, symbol: str, venue: str = "", currency: str = ""
    ) -> FundamentalsSnapshot: ...


@dataclass(frozen=True, slots=True)
class Candle:
    open_time: datetime
    close_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal | None = None
    is_closed: bool = True
    quality_flags: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProviderResult:
    candles: tuple[Candle, ...]
    provenance: ProviderProvenance
    request_count: int = 1
    next_page_token: str | None = None


@dataclass(slots=True)
class ProviderError(Exception):
    code: ProviderErrorCode
    message: str
    provider: str | None = None
    retry_after_seconds: int | None = None

    def __post_init__(self) -> None:
        self.message = _sanitize_error(self.message)
        Exception.__init__(self, self.message)
        if self.retry_after_seconds is not None:
            self.retry_after_seconds = max(0, min(self.retry_after_seconds, 86_400))

    @classmethod
    def from_exception(
        cls, code: ProviderErrorCode, error: BaseException, provider: str | None = None
    ) -> ProviderError:
        return cls(code=code, message=str(error), provider=provider)


def parse_retry_after(value: object, *, now: datetime | None = None) -> int | None:
    """Normalize a trusted HTTP Retry-After delta/date, not an upstream message."""
    if type(value) is int:
        return max(0, min(value, 86_400))
    if not isinstance(value, str) or len(value) > 64:
        return None
    if value.isascii() and value.isdigit():
        return max(0, min(int(value), 86_400))
    try:
        retry_at = parsedate_to_datetime(value)
        if retry_at.tzinfo is None:
            return None
        return max(
            0, min(int((retry_at - (now or datetime.now(timezone.utc))).total_seconds()), 86_400)
        )
    except (TypeError, ValueError, OverflowError):
        return None


def _sanitize_error(message: str) -> str:
    message = re.sub(r"(?i)bearer\s+[^\s,;]+", "[redacted]", message)
    message = re.sub(
        r"(?i)(api[-_ ]?key|secret|token|password)\s*[:=]\s*[^\s,;]+", r"\1=[redacted]", message
    )
    message = re.sub(r"https?://[^\s]+", "[redacted-url]", message)
    return " ".join(message.split())[:_MAX_ERROR_MESSAGE] or "provider request failed"


class MarketDataProvider(Protocol):
    @property
    def name(self) -> str: ...

    def capabilities(self) -> tuple[ProviderCapability, ...]: ...

    def historical_bars(self, request: DataRequest) -> ProviderResult: ...


__all__ = [
    "Adjustment",
    "CapabilityError",
    "Candle",
    "DataRequest",
    "Feed",
    "FundamentalsProvider",
    "FundamentalsSnapshot",
    "Instrument",
    "InstrumentType",
    "Interval",
    "MarketDataProvider",
    "ProviderCapability",
    "ProviderError",
    "ProviderErrorCode",
    "ProviderProvenance",
    "ProviderResult",
    "QuoteProvider",
    "QuoteSnapshot",
    "validate_capability",
]
