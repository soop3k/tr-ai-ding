from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, cast

import httpx

from .provider_port import (
    Candle as ProviderCandle,
)

# Compatibility result/value objects used by the legacy provider module. The
# production adapters use the normalized provider-port contracts directly.
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    intervals: tuple[str, ...]
    operations: tuple[str, ...]
    instrument_types: tuple[str, ...]
    limits: dict[str, int]
    configured: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "intervals": list(self.intervals),
            "operations": list(self.operations),
            "instrument_types": list(self.instrument_types),
            "limits": dict(self.limits),
            "configured": self.configured,
        }


@dataclass(frozen=True, slots=True)
class ProviderSearchResult:
    symbol: str
    name: str
    exchange: str
    currency: str
    instrument_type: str
    provider: str
    capabilities: dict[str, Any]


@dataclass(frozen=True, slots=True)
class ProviderQuote:
    symbol: str
    price: Decimal | None
    currency: str
    as_of: datetime | None
    provider: str
    delayed: bool | None
    exchange: str


@dataclass(frozen=True, slots=True)
class ProviderFundamentals:
    symbol: str
    as_of: datetime | None
    provider: str
    currency: str
    values: dict[str, Decimal | str | None]
    units: dict[str, str]
    exchange: str = ""


@dataclass(frozen=True, slots=True)
class ProviderResult:
    provider: str
    symbol: str
    currency: str
    exchange: str
    candles: list[ProviderCandle]
    latency_ms: int
    capabilities: dict[str, Any]


class MarketProviderError(Exception):
    code = "PROVIDER_UNAVAILABLE"


class RateLimited(MarketProviderError):
    code = "RATE_LIMITED"


class UnsupportedInterval(MarketProviderError):
    code = "UNSUPPORTED_CAPABILITY"


class InvalidProviderData(MarketProviderError):
    code = "DATA_INCOMPATIBLE"


class NotConfigured(MarketProviderError):
    code = "NOT_CONFIGURED"


class UnsupportedOperation(MarketProviderError):
    code = "UNSUPPORTED_CAPABILITY"


INTERVAL_MINUTES = {"1D": 24 * 60, "1H": 60, "15m": 15}
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_CANDLES = 5000
MAX_SEARCH_RESULTS = 50
MAX_SYMBOL_LENGTH = 64
TWELVE_INTERVALS = {"15m": "15min", "1H": "1h", "1D": "1day"}
TWELVE_INSTRUMENT_TYPE_ALIASES = {
    "STOCK": "STOCK",
    "COMMON STOCK": "STOCK",
    "EQUITY": "STOCK",
    "ETF": "ETF",
    "EXCHANGE TRADED FUND": "ETF",
}

VENUE_ALIASES = {
    "NASDAQ": "NASDAQ",
    "NMS": "NASDAQ",
    "XNAS": "NASDAQ",
    "XNGS": "NASDAQ",
    "NYSE": "NYSE",
    "NYQ": "NYSE",
    "XNYS": "NYSE",
    "NYSEARCA": "NYSEARCA",
    "ARCA": "NYSEARCA",
    "ARCX": "NYSEARCA",
    "AMEX": "AMEX",
    "ASE": "AMEX",
}


def normalize_venue(value: str) -> str:
    normalized = value.strip().upper().replace(" ", "")
    return VENUE_ALIASES.get(normalized, normalized)


def validate_provider_identity(
    *,
    provider: str,
    response_provider: str,
    response_symbol: str,
    expected_symbol: str,
    response_currency: str,
    expected_currency: str,
    response_exchange: str | None = None,
    expected_exchange: str | None = None,
) -> None:
    """Reject provider snapshots that cannot be tied to the requested instrument."""
    if response_provider.strip().upper() != provider.strip().upper():
        raise InvalidProviderData("provider identity does not match the requested provider")
    if (
        not response_symbol.strip()
        or response_symbol.strip().upper() != expected_symbol.strip().upper()
    ):
        raise InvalidProviderData("provider identity does not match the requested symbol")
    if (
        not response_currency.strip()
        or response_currency.strip().upper() != expected_currency.strip().upper()
    ):
        raise InvalidProviderData("provider identity does not match the requested currency")
    if expected_exchange is not None:
        if not response_exchange or not normalize_venue(response_exchange):
            raise InvalidProviderData("provider identity metadata is incomplete")
        if normalize_venue(response_exchange) != normalize_venue(expected_exchange):
            raise InvalidProviderData("provider identity does not match the requested exchange")


def _validate_returned_symbol(*, response_symbol: Any, expected_symbol: str) -> str:
    symbol = str(response_symbol or "").strip()
    if not symbol or symbol.upper() != expected_symbol.strip().upper():
        raise InvalidProviderData("provider identity does not match the requested symbol")
    return symbol


def _validate_search_identity(
    results: list[ProviderSearchResult],
    *,
    symbol: str,
    exchange: str,
    currency: str,
    instrument_type: str,
) -> None:
    requested_symbol = symbol.strip().upper()
    candidate = next(
        (item for item in results if item.symbol.strip().upper() == requested_symbol), None
    )
    if candidate is None:
        raise MarketProviderError("provider symbol does not match the requested identity")
    if not candidate.exchange or not candidate.currency or not candidate.instrument_type:
        raise MarketProviderError("provider identity metadata is incomplete")
    if normalize_venue(candidate.exchange) != normalize_venue(exchange):
        raise MarketProviderError("provider identity does not match the requested exchange")
    if candidate.currency.strip().upper() != currency.strip().upper():
        raise MarketProviderError("provider identity does not match the requested currency")
    if candidate.instrument_type.strip().upper() != instrument_type.strip().upper():
        raise MarketProviderError("provider identity does not match the requested instrument type")


def _decimal(value: Any) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise InvalidProviderData("provider returned a non-numeric price") from exc
    if not result.is_finite() or result < 0:
        raise InvalidProviderData("provider returned an invalid price")
    return result


def _fundamental_decimal(value: Any) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise InvalidProviderData("provider returned a non-numeric fundamental") from exc
    if not result.is_finite():
        raise InvalidProviderData("provider returned an invalid fundamental")
    return result


def _parse_provider_timestamp(value: Any) -> datetime:
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value, tz=timezone.utc)
    if not isinstance(value, str):
        raise InvalidProviderData("provider returned an invalid timestamp")
    normalized = value.replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise InvalidProviderData("provider returned an invalid timestamp") from exc
    return (
        parsed.replace(tzinfo=timezone.utc)
        if parsed.tzinfo is None
        else parsed.astimezone(timezone.utc)
    )


class TwelveDataProvider:
    name = "TWELVE_DATA"
    base_url = "https://api.twelvedata.com"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        timeout_seconds: float = 10.0,
        client: httpx.Client | None = None,
    ) -> None:
        self.api_key = (
            api_key if api_key is not None else os.getenv("TWELVE_DATA_API_KEY", "")
        ).strip()
        self.timeout_seconds = min(max(timeout_seconds, 0.1), 30.0)
        self._client = client

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            intervals=tuple(sorted(TWELVE_INTERVALS)),
            operations=("candles", "search", "quote", "fundamentals", "test")
            if self.configured
            else (),
            instrument_types=("STOCK", "ETF"),
            limits={"max_response_bytes": MAX_RESPONSE_BYTES, "max_candles": MAX_CANDLES},
            configured=self.configured,
        )

    def _ensure_configured(self) -> None:
        if not self.configured:
            raise NotConfigured("Twelve Data is not configured")

    def _request(self, endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
        self._ensure_configured()
        client = self._client or httpx.Client(timeout=httpx.Timeout(self.timeout_seconds))
        close_client = self._client is None
        content = bytearray()
        try:
            with client.stream(
                "GET",
                f"{self.base_url}/{endpoint.lstrip('/')}",
                params=params,
                headers={
                    "Accept": "application/json",
                    "Authorization": f"apikey {self.api_key}",
                    "User-Agent": "trading-mvp/1.0",
                },
            ) as response:
                if response.status_code == 429:
                    raise RateLimited("provider rate limit reached")
                if response.status_code >= 400:
                    raise MarketProviderError(f"provider returned HTTP {response.status_code}")
                if int(response.headers.get("content-length", "0") or 0) > MAX_RESPONSE_BYTES:
                    raise InvalidProviderData("provider response exceeded the size limit")
                for chunk in response.iter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_RESPONSE_BYTES:
                        raise InvalidProviderData("provider response exceeded the size limit")
        except httpx.TimeoutException as exc:
            raise MarketProviderError("provider request timed out") from exc
        except httpx.HTTPError as exc:
            raise MarketProviderError("provider request failed") from exc
        finally:
            if close_client:
                client.close()
        try:
            body = json.loads(bytes(content))
        except (TypeError, ValueError) as exc:
            raise InvalidProviderData("provider returned invalid JSON") from exc
        if not isinstance(body, dict):
            raise InvalidProviderData("provider returned an invalid object")
        if body.get("status") == "error" or body.get("code") not in (None, 200):
            message = str(body.get("message") or "provider returned an error")
            if "limit" in message.lower() or "quota" in message.lower():
                raise RateLimited("provider rate limit reached")
            # Upstream messages are untrusted and may echo query parameters,
            # including the credential that was sent with this request.
            raise MarketProviderError("provider request failed")
        return cast(dict[str, Any], body)

    def search(self, query: str, *, limit: int = 20) -> list[ProviderSearchResult]:
        if not query.strip():
            raise ValueError("search query must not be empty")
        bounded_limit = min(max(limit, 1), MAX_SEARCH_RESULTS)
        body = self._request("symbol_search", {"symbol": query.strip()})
        data = body.get("data")
        if not isinstance(data, list):
            raise InvalidProviderData("provider returned malformed search data")
        results: list[ProviderSearchResult] = []
        for item in data[:bounded_limit]:
            if not isinstance(item, dict):
                continue
            symbol = str(item.get("symbol") or "").strip()
            if not symbol:
                continue
            raw_instrument_type = (
                str(item.get("instrument_type") or item.get("type") or "STOCK").strip().upper()
            )
            instrument_type = TWELVE_INSTRUMENT_TYPE_ALIASES.get(
                raw_instrument_type, raw_instrument_type
            )
            results.append(
                ProviderSearchResult(
                    symbol=symbol[:64],
                    name=str(item.get("instrument_name") or item.get("name") or symbol)[:200],
                    exchange=str(item.get("exchange") or "")[:32],
                    currency=str(item.get("currency") or "")[:8],
                    instrument_type=instrument_type[:16],
                    provider=self.name,
                    capabilities=self.capabilities().as_dict(),
                )
            )
        return results

    def fetch_candles(
        self, *, symbol: str, interval: str, start: datetime, end: datetime
    ) -> ProviderResult:
        if interval not in TWELVE_INTERVALS:
            raise UnsupportedInterval(f"unsupported Twelve Data interval: {interval}")
        body = self._request(
            "time_series",
            {
                "symbol": symbol,
                "interval": TWELVE_INTERVALS[interval],
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
                "outputsize": MAX_CANDLES,
            },
        )
        values = body.get("values")
        if not isinstance(values, list) or not values:
            raise MarketProviderError("provider returned no usable candles")
        if len(values) > MAX_CANDLES:
            raise InvalidProviderData("provider returned too many candles")
        meta = body.get("meta") or {}
        _validate_returned_symbol(response_symbol=meta.get("symbol"), expected_symbol=symbol)
        candles: list[ProviderCandle] = []
        for item in values:
            if not isinstance(item, dict):
                raise InvalidProviderData("provider returned malformed candle data")
            try:
                open_time = _parse_provider_timestamp(item.get("datetime"))
                values_decimal = [
                    _decimal(item.get(key)) for key in ("open", "high", "low", "close")
                ]
            except (InvalidProviderData, TypeError) as exc:
                raise InvalidProviderData("provider returned malformed OHLC data") from exc
            if values_decimal[1] < max(
                values_decimal[0], values_decimal[2], values_decimal[3]
            ) or values_decimal[2] > min(values_decimal[0], values_decimal[1], values_decimal[3]):
                raise InvalidProviderData("provider returned invalid OHLC bounds")
            raw_volume = item.get("volume")
            volume = _decimal(raw_volume) if raw_volume not in (None, "") else None
            candles.append(
                ProviderCandle(
                    open_time=open_time,
                    close_time=open_time + timedelta(minutes=INTERVAL_MINUTES[interval]),
                    open=values_decimal[0],
                    high=values_decimal[1],
                    low=values_decimal[2],
                    close=values_decimal[3],
                    volume=volume,
                    is_closed=open_time < datetime.now(timezone.utc),
                    quality_flags=(),
                )
            )
        return ProviderResult(
            provider=self.name,
            symbol=symbol,
            currency=str(meta.get("currency") or "").strip()[:8],
            exchange=str(meta.get("exchange") or "").strip()[:32],
            candles=candles,
            latency_ms=0,
            capabilities=self.capabilities().as_dict(),
        )

    def quote(self, *, symbol: str) -> ProviderQuote:
        body = self._request("quote", {"symbol": symbol})
        response_symbol = _validate_returned_symbol(
            response_symbol=body.get("symbol"), expected_symbol=symbol
        )
        raw_as_of = body.get("datetime") or body.get("timestamp")
        as_of = _parse_provider_timestamp(raw_as_of) if raw_as_of is not None else None
        raw_price = body.get("price") or body.get("close")
        quote = ProviderQuote(
            symbol=response_symbol,
            price=_decimal(raw_price) if raw_price not in (None, "") else None,
            currency=str(body.get("currency") or "")[:8],
            as_of=as_of,
            provider=self.name,
            delayed=None,
            exchange=str(body.get("exchange") or "")[:32],
        )
        validate_provider_identity(
            provider=self.name,
            response_provider=quote.provider,
            response_symbol=quote.symbol,
            expected_symbol=symbol,
            response_currency=quote.currency,
            expected_currency=quote.currency,
            response_exchange=quote.exchange,
            expected_exchange=quote.exchange,
        )
        return quote

    def fundamentals(self, *, symbol: str) -> ProviderFundamentals:
        body = self._request("statistics", {"symbol": symbol})
        response_symbol = _validate_returned_symbol(
            response_symbol=body.get("symbol") or (body.get("meta") or {}).get("symbol"),
            expected_symbol=symbol,
        )
        values: dict[str, Decimal | str | None] = {}
        units: dict[str, str] = {}
        for key in (
            "market_capitalization",
            "market_cap",
            "trailing_pe",
            "pe_ratio",
            "revenue",
            "earnings",
        ):
            raw = body.get(key)
            if raw in (None, ""):
                values[key] = None
            else:
                try:
                    values[key] = _fundamental_decimal(raw)
                except InvalidProviderData:
                    values[key] = str(raw)[:200]
        for key in ("name", "sector", "industry"):
            values[key] = str(body[key])[:200] if body.get(key) is not None else None
        fundamentals = ProviderFundamentals(
            symbol=response_symbol,
            as_of=(
                _parse_provider_timestamp(body.get("timestamp") or body.get("datetime"))
                if body.get("timestamp") is not None or body.get("datetime") is not None
                else None
            ),
            provider=self.name,
            currency=str(body.get("currency") or "")[:8],
            values=values,
            units=units,
            exchange=str(
                body.get("exchange") or (body.get("meta") or {}).get("exchange") or ""
            ).strip()[:32],
        )
        if not fundamentals.exchange:
            raise InvalidProviderData("provider fundamentals omitted exchange identity")
        validate_provider_identity(
            provider=self.name,
            response_provider=fundamentals.provider,
            response_symbol=fundamentals.symbol,
            expected_symbol=symbol,
            response_currency=fundamentals.currency,
            expected_currency=fundamentals.currency,
        )
        return fundamentals

    def validate_identity(
        self,
        *,
        symbol: str,
        exchange: str,
        currency: str = "",
        instrument_type: str = "",
    ) -> ProviderResult:
        _validate_search_identity(
            self.search(symbol, limit=MAX_SEARCH_RESULTS),
            symbol=symbol,
            exchange=exchange,
            currency=currency,
            instrument_type=instrument_type,
        )
        result = self.fetch_candles(
            symbol=symbol,
            interval="1D",
            start=datetime.now(timezone.utc) - timedelta(days=14),
            end=datetime.now(timezone.utc),
        )
        if not result.exchange or not result.currency:
            raise MarketProviderError("provider identity metadata is incomplete")
        if normalize_venue(result.exchange) != normalize_venue(exchange):
            raise MarketProviderError("provider identity does not match the requested exchange")
        if result.currency.upper() != currency.upper():
            raise MarketProviderError("provider identity does not match the requested currency")
        return result

    def test(self, symbol: str = "AAPL") -> ProviderResult:
        now = datetime.now(timezone.utc)
        return self.fetch_candles(
            symbol=symbol, interval="1D", start=now - timedelta(days=14), end=now
        )
