"""Bounded Twelve Data historical bars; no SDK, trading API or global credentials."""

from collections.abc import Callable
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, InvalidOperation
import json
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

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
)

PROVIDER = "TWELVE_DATA"
ADAPTER_VERSION = "twelve-data-v1"
_ENDPOINT = "https://api.twelvedata.com/time_series"
_MAX_BODY_BYTES = 1_000_000
_INTERVALS = {Interval.DAY: "1day"}
_KEY_FORMAT = re.compile(r"[A-Za-z0-9_-]{1,256}")


def valid_api_key(key: str) -> bool:
    return bool(_KEY_FORMAT.fullmatch(key))


def _error(code: ProviderErrorCode) -> ProviderError:
    return ProviderError(code, "Twelve Data request did not return usable data.", PROVIDER)


def _mapped_error(code: int) -> ProviderError:
    return _error(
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
            or not re.fullmatch(r"[A-Z0-9]{4}", request.instrument.exchange)
        ):
            raise _error(ProviderErrorCode.UNSUPPORTED_CAPABILITY)
        if request.feed != Feed.TWELVE_DATA or request.adjustment != Adjustment.RAW:
            raise _error(ProviderErrorCode.DATA_INCOMPATIBLE)
        try:
            exchange_zone = ZoneInfo(request.instrument.timezone)
        except (ValueError, ZoneInfoNotFoundError):
            raise _error(ProviderErrorCode.DATA_INCOMPATIBLE) from None

        mic = request.instrument.exchange
        # Twelve Data identifies the NASDAQ Global Select listing separately
        # from Alpaca's operating MIC. Only the probe's known listing is aliased.
        if mic == "XNAS" and request.instrument.ticker == "AAPL":
            mic = "XNGS"
        # Include the partial boundary date then apply the exact UTC half-open
        # interval locally. The supported daily window is at most 366 days.
        outputsize = min(368, request.limit + 2)
        payload = self._fetch(
            {
                "symbol": request.instrument.ticker,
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
                "symbol": request.instrument.ticker,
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
                provider_symbol=request.instrument.ticker,
                feed=Feed.TWELVE_DATA,
                adjustment=Adjustment.RAW,
                delayed=True,
                adapter_version=ADAPTER_VERSION,
                fetched_at=now,
            ),
        )

    def _fetch(self, params: dict[str, str]) -> dict[str, Any]:
        try:
            with (
                httpx.Client(
                    transport=self._transport,
                    timeout=httpx.Timeout(5),
                    follow_redirects=False,
                    trust_env=False,
                ) as client,
                client.stream(
                    "GET",
                    _ENDPOINT,
                    params=params,
                    headers={
                        "Authorization": f"apikey {self._api_key}",
                        "Accept": "application/json",
                    },
                ) as response,
            ):
                if response.status_code != 200:
                    raise _mapped_error(response.status_code)
                raw = bytearray()
                for chunk in response.iter_bytes(chunk_size=8192):
                    raw.extend(chunk)
                    if len(raw) > _MAX_BODY_BYTES:
                        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            payload = json.loads(raw)
        except httpx.RequestError:
            raise _error(ProviderErrorCode.PROVIDER_UNAVAILABLE) from None
        except (UnicodeError, ValueError):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE) from None
        if not isinstance(payload, dict):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        if payload.get("status") == "error":
            code = payload.get("code")
            raise _mapped_error(code if type(code) is int else 0)
        if payload.get("status") != "ok":
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        return payload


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
        quality_flags=("DELAYED", "SESSION_UNKNOWN"),
    )
