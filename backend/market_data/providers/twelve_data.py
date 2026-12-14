"""Bounded Twelve Data historical bars; no SDK, trading API or global credentials."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from ..provider_admission import provider_request_slot
from ..provider_port import (
    Adjustment,
    Candle,
    DataRequest,
    Feed,
    InstrumentType,
    Interval,
    ProviderCapability,
    ProviderError,
    ProviderErrorCode,
    ProviderProvenance,
    ProviderResult,
    FundamentalsProvider,
    FundamentalsSnapshot,
    QuoteProvider,
    QuoteSnapshot,
    parse_retry_after,
)

PROVIDER = "TWELVE_DATA"
ADAPTER_VERSION = "twelve-data-v1"
_BASE_URL = "https://api.twelvedata.com/"
SYMBOL_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}"
_MAX_BODY_BYTES = 1_000_000
_INTERVALS = {Interval.DAY: "1day"}
_KEY_FORMAT = re.compile(r"[A-Za-z0-9_-]{1,256}")


def valid_api_key(key: str) -> bool:
    return bool(_KEY_FORMAT.fullmatch(key))


def _error(code: ProviderErrorCode) -> ProviderError:
    return ProviderError(code, "Twelve Data request did not return usable data.", PROVIDER)


def _mapped_error(code: int, retry_after: int | None = None) -> ProviderError:
    error = _error(
        ProviderErrorCode.AUTHENTICATION_FAILED
        if code == 401
        else ProviderErrorCode.RATE_LIMITED
        if code == 429
        else ProviderErrorCode.UNSUPPORTED_CAPABILITY
        if code in {400, 403, 404, 414}
        else ProviderErrorCode.PROVIDER_UNAVAILABLE
        if code >= 500 or 300 <= code < 400
        else ProviderErrorCode.INVALID_PROVIDER_RESPONSE
    )
    if error.code is ProviderErrorCode.RATE_LIMITED:
        error.retry_after_seconds = retry_after
    return error


class TwelveDataAdapter:
    name = PROVIDER

    def __init__(
        self,
        *,
        api_key: str,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
        verified: tuple[ProviderCapability, ...] = (),
    ) -> None:
        self._api_key = api_key
        self._transport = transport
        self._clock = clock
        self._verified = verified
        self.quota_remaining: int | None = None

    def capabilities(self) -> tuple[ProviderCapability, ...]:
        # A key alone is not evidence of an entitlement.
        return self._verified if valid_api_key(self._api_key) else ()

    def historical_bars(self, request: DataRequest) -> ProviderResult:
        if not valid_api_key(self._api_key):
            raise _error(ProviderErrorCode.AUTHENTICATION_FAILED)
        interval = _INTERVALS.get(request.interval)
        if (
            interval is None
            or request.instrument.instrument_type not in InstrumentType
            or not re.fullmatch(r"[A-Z0-9]{4}", request.venue)
        ):
            raise _error(ProviderErrorCode.UNSUPPORTED_CAPABILITY)
        if request.feed != Feed.TWELVE_DATA or request.adjustment != Adjustment.RAW:
            raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)
        try:
            exchange_zone = ZoneInfo(request.instrument.timezone)
        except (ValueError, ZoneInfoNotFoundError):
            raise _error(ProviderErrorCode.DATA_INCOMPATIBLE) from None

        mic = request.venue
        # Include the partial boundary date then apply the exact UTC half-open
        # interval locally. The supported daily window is at most 366 days.
        outputsize = min(368, request.limit + 2)
        payload = self._fetch(
            {
                "symbol": request.symbol,
                "mic_code": mic,
                "interval": interval,
                "start_date": request.start.astimezone(exchange_zone).date().isoformat(),
                "end_date": request.end.astimezone(exchange_zone).date().isoformat(),
                "order": "asc",
                "outputsize": str(outputsize),
                "adjust": "none",
            }
        )
        meta = payload.get("meta")
        if not isinstance(meta, dict):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        if any(
            meta.get(field) != expected
            for field, expected in {
                "symbol": request.symbol,
                "mic_code": mic,
                "currency": request.instrument.currency,
                "exchange_timezone": request.instrument.timezone,
                "interval": interval,
            }.items()
        ):
            raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)

        rows = payload.get("values")
        if not isinstance(rows, list) or len(rows) > outputsize:
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        now = self._clock()
        by_open: dict[datetime, Candle] = {}
        for row in rows:
            candle = _normalize(row, exchange_zone, now)
            if not request.start <= candle.open_time < request.end:
                continue
            existing = by_open.get(candle.open_time)
            if existing is not None and existing != candle:
                raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            by_open[candle.open_time] = candle
        return ProviderResult(
            candles=tuple(by_open[key] for key in sorted(by_open)[: request.limit]),
            provenance=ProviderProvenance(
                provider=self.name,
                provider_symbol=request.symbol,
                feed=Feed.TWELVE_DATA,
                adjustment=Adjustment.RAW,
                delayed=True,
                adapter_version=ADAPTER_VERSION,
                fetched_at=now,
            ),
        )

    def _fetch(self, params: dict[str, str], *, endpoint: str = "time_series") -> dict[str, Any]:
        if not valid_api_key(self._api_key):
            raise _error(ProviderErrorCode.AUTHENTICATION_FAILED)
        try:
            with (
                provider_request_slot("TWELVE_DATA"),
                httpx.Client(
                    transport=self._transport,
                    timeout=httpx.Timeout(5),
                    follow_redirects=False,
                    trust_env=False,
                ) as client,
                client.stream(
                    "GET",
                    _BASE_URL + endpoint,
                    params=params,
                    headers={
                        "Authorization": f"apikey {self._api_key}",
                        "Accept": "application/json",
                    },
                ) as response,
            ):
                retry_after = parse_retry_after(
                    response.headers.get("Retry-After"), now=self._clock()
                )
                credits = response.headers.get("api-credits-left")
                self.quota_remaining = (
                    int(credits) if credits and len(credits) <= 9 and credits.isdecimal() else None
                )
                if response.status_code != 200:
                    raise _mapped_error(response.status_code, retry_after)
                raw = bytearray()
                for chunk in response.iter_bytes(chunk_size=8192):
                    raw.extend(chunk)
                    if len(raw) > _MAX_BODY_BYTES:
                        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            payload = json.loads(raw, parse_float=Decimal)
        except httpx.RequestError:
            raise _error(ProviderErrorCode.PROVIDER_UNAVAILABLE) from None
        except (UnicodeError, ValueError, RecursionError, InvalidOperation):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE) from None
        if not isinstance(payload, dict):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        if payload.get("status") == "error":
            code = payload.get("code")
            raise _mapped_error(code if type(code) is int else 0, retry_after)
        if endpoint == "time_series" and payload.get("status") != "ok":
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        return payload


@dataclass(frozen=True, slots=True)
class DiscoveredInstrument:
    symbol: str
    name: str
    exchange: str
    currency: str
    timezone: str
    instrument_type: InstrumentType


class TwelveDataReadAdapter(TwelveDataAdapter, QuoteProvider, FundamentalsProvider):
    """Bounded discovery and typed snapshots over the same market-data transport."""

    def search(self, query: str, *, limit: int = 50) -> tuple[DiscoveredInstrument, ...]:
        bounded_limit = min(max(limit, 1), 50)
        payload = self._fetch(
            {"symbol": query, "outputsize": str(bounded_limit)}, endpoint="symbol_search"
        )
        rows = payload.get("data")
        if not isinstance(rows, list) or len(rows) > bounded_limit:
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        results = []
        for row in rows:
            if not isinstance(row, dict):
                raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            instrument_type = {
                "Common Stock": InstrumentType.STOCK,
                "ETF": InstrumentType.ETF,
            }.get(str(row.get("instrument_type")))
            symbol, mic, currency, zone, name = (
                row.get(key)
                for key in (
                    "symbol",
                    "mic_code",
                    "currency",
                    "exchange_timezone",
                    "instrument_name",
                )
            )
            if (
                not instrument_type
                or not isinstance(symbol, str)
                or not re.fullmatch(SYMBOL_PATTERN, symbol)
                or not isinstance(mic, str)
                or not re.fullmatch(r"[A-Z0-9]{4}", mic)
                or not isinstance(currency, str)
                or not re.fullmatch(r"[A-Z]{3}", currency)
                or not isinstance(zone, str)
                or len(zone) > 64
                or not isinstance(name, str)
                or not name.strip()
            ):
                continue
            try:
                ZoneInfo(zone)
            except (ValueError, ZoneInfoNotFoundError):
                continue
            results.append(
                DiscoveredInstrument(
                    symbol.upper(),
                    " ".join(name.split())[:200],
                    mic,
                    currency,
                    zone,
                    instrument_type,
                )
            )
        return tuple(results)

    def quote(self, *, symbol: str, venue: str = "") -> QuoteSnapshot:
        value = self._fetch(_snapshot_query(symbol, venue), endpoint="quote")
        exchange = _snapshot_identity(value, symbol, venue)
        currency = _snapshot_currency(value)
        timestamp = value.get("last_quote_at")
        if timestamp is None:
            timestamp = value.get("timestamp")
        raw_price = value.get("close")
        price = _optional_decimal(raw_price)
        return QuoteSnapshot(
            provider=PROVIDER,
            symbol=symbol,
            currency=currency,
            as_of=_optional_epoch(timestamp),
            price=price,
            feed=Feed.TWELVE_DATA,
            exchange=exchange,
        )

    def fundamentals(
        self, *, symbol: str, venue: str = "", currency: str = ""
    ) -> FundamentalsSnapshot:
        query = _snapshot_query(symbol, venue)
        unsupported_fields = []
        provenance: dict[str, tuple[str, datetime | None]] = {}
        values: dict[str, Decimal | str | None] = {
            "market_capitalization": None,
            "sector": None,
            "industry": None,
        }
        try:
            value = self._fetch(query, endpoint="statistics")
            meta, statistics = value.get("meta"), value.get("statistics")
            if not isinstance(meta, dict) or not isinstance(statistics, dict):
                raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            venue = _snapshot_identity(meta, symbol, venue)
            reported_currency = _snapshot_currency(meta)
            if currency and reported_currency != currency:
                raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)
            currency = reported_currency
            metrics = statistics.get("valuations_metrics")
            if metrics is not None and not isinstance(metrics, dict):
                raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            market_cap = _optional_decimal(
                metrics.get("market_capitalization") if metrics else None
            )
            if market_cap is not None:
                values["market_capitalization"] = market_cap
                provenance["market_capitalization"] = (
                    "STATISTICS",
                    _optional_epoch(meta.get("timestamp")),
                )
        except ProviderError as error:
            if error.code is not ProviderErrorCode.UNSUPPORTED_CAPABILITY:
                raise
            unsupported_fields.append("market_capitalization")
            if not currency or not venue:
                # A profile lacks currency: require a verified mapping when
                # no statistics endpoint can confirm it.
                raise

        try:
            profile = self._fetch(_snapshot_query(symbol, venue), endpoint="profile")
            _snapshot_identity(profile, symbol, venue)
            for field in ("sector", "industry"):
                raw = profile.get(field)
                if isinstance(raw, str) and raw.strip():
                    values[field] = raw.strip()[:200]
                    provenance[field] = ("PROFILE", _optional_epoch(profile.get("timestamp")))
        except ProviderError as error:
            if error.code is not ProviderErrorCode.UNSUPPORTED_CAPABILITY:
                raise
            if len(unsupported_fields) == 1:
                raise  # both endpoints are unsupported
            unsupported_fields.extend(("sector", "industry"))

        timestamps = {as_of for _endpoint, as_of in provenance.values()}
        return FundamentalsSnapshot(
            provider=PROVIDER,
            symbol=symbol,
            currency=currency,
            as_of=next(iter(timestamps)) if len(timestamps) == 1 else None,
            values=values,
            units={"market_capitalization": currency},
            feed=Feed.TWELVE_DATA,
            exchange=venue,
            unsupported_fields=tuple(unsupported_fields),
            field_provenance=provenance,
        )


def _snapshot_query(symbol: str, venue: str) -> dict[str, str]:
    if not re.fullmatch(SYMBOL_PATTERN, symbol):
        raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)
    if venue and not re.fullmatch(r"[A-Z0-9]{4}", venue):
        raise _error(ProviderErrorCode.UNSUPPORTED_CAPABILITY)
    return {"symbol": symbol, "mic_code": venue} if venue else {"symbol": symbol}


def _snapshot_identity(body: dict[str, Any], symbol: str, venue: str) -> str:
    returned_mic = body.get("mic_code")
    if (
        body.get("symbol") != symbol
        or not isinstance(returned_mic, str)
        or not re.fullmatch(r"[A-Z0-9]{4}", returned_mic)
        or (venue and returned_mic != venue)
    ):
        raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)
    return returned_mic


def _snapshot_currency(body: dict[str, Any]) -> str:
    currency = body.get("currency")
    if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
        raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)
    return currency


def _optional_epoch(value: object) -> datetime | None:
    if value is None:
        return None
    if type(value) is not int:
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
    try:
        return datetime.fromtimestamp(value, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE) from None


def _optional_decimal(value: object) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return _decimal(str(value) if isinstance(value, Decimal) else value, 26, 10)
    except (InvalidOperation, ValueError):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE) from None


def _decimal(value: object, max_integer_digits: int, max_scale: int) -> Decimal:
    if not isinstance(value, (str, int)) or isinstance(value, bool) or len(str(value)) > 40:
        raise ValueError
    numeric = Decimal(value)
    exponent = numeric.as_tuple().exponent
    if (
        not isinstance(exponent, int)
        or exponent < -max_scale
        or numeric.adjusted() >= max_integer_digits
        or numeric < 0
    ):
        raise ValueError
    return numeric


def _normalize(row: object, zone: ZoneInfo, fetched_at: datetime) -> Candle:
    try:
        if not isinstance(row, dict):
            raise ValueError
        session_date = date.fromisoformat(row["datetime"])
        start = datetime.combine(session_date, time.min, tzinfo=zone).astimezone(timezone.utc)
        end = datetime.combine(session_date + timedelta(days=1), time.min, tzinfo=zone).astimezone(
            timezone.utc
        )
        opening, high, low, close = (
            _decimal(row[key], 14, 10) for key in ("open", "high", "low", "close")
        )
        if (
            low <= 0
            or low > min(opening, close)
            or high < max(opening, close)
            or start > fetched_at
        ):
            raise ValueError
        volume = None if row.get("volume") is None else _decimal(row["volume"], 26, 4)
    except (InvalidOperation, KeyError, OverflowError, TypeError, ValueError):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE) from None
    # The date label is not an authoritative exchange schedule. Use a
    # conservative day boundary until verified session metadata is available.
    return Candle(
        start,
        end,
        opening,
        high,
        low,
        close,
        volume,
        is_closed=end <= fetched_at,
        quality_flags=("DELAYED", "SESSION_UNKNOWN")
        + (("OPEN_CANDLE",) if end > fetched_at else ()),
    )
