"""Read-only Alpaca Assets transport. No trading or brokerage client is used."""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from time import monotonic
from typing import Final
from urllib.parse import quote

import httpx

from market_data.provider_port import ProviderError, ProviderErrorCode

SYMBOL_PATTERN: Final = r"[A-Za-z0-9][A-Za-z0-9._-]{0,31}"
_ASSETS_URL: Final = "https://paper-api.alpaca.markets/v2/assets"
_MAX_PAYLOAD: Final = 16 * 1024 * 1024
_TIMEOUT_SECONDS: Final = 5.0
_VENUES: Final = {
    "AMEX": "XASE",
    "ARCA": "ARCX",
    "BATS": "BATS",
    "NASDAQ": "XNAS",
    "NYSE": "XNYS",
    "NYSEARCA": "ARCX",
}


@dataclass(frozen=True, slots=True)
class AlpacaAsset:
    symbol: str
    exchange: str
    asset_class: str
    status: str
    name: str


def _error(code: ProviderErrorCode) -> ProviderError:
    return ProviderError(
        code, "Alpaca asset metadata could not be verified.", provider="alpaca"
    )


def _normalize(payload: object) -> AlpacaAsset | None:
    if not isinstance(payload, dict):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
    asset_class, status = payload.get("class"), payload.get("status")
    if not isinstance(asset_class, str) or not isinstance(status, str):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
    if asset_class != "us_equity" or status != "active":
        return None
    symbol, exchange, name = (
        payload.get(key) for key in ("symbol", "exchange", "name")
    )
    if not isinstance(exchange, str):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
    venue = _VENUES.get(exchange)
    if venue is None:
        return None
    if not isinstance(symbol, str) or not isinstance(name, str):
        raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
    if not re.fullmatch(SYMBOL_PATTERN, symbol) or not name.strip():
        return None
    name = " ".join(name.split())[:200]
    return AlpacaAsset(symbol.upper(), venue, asset_class, status, name)


class AlpacaAssetsAdapter:
    def __init__(
        self,
        api_key: str,
        api_secret: str,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._api_secret = api_secret
        self._transport = transport

    def search(
        self, prefix: str, *, exchange: str | None = None
    ) -> tuple[AlpacaAsset, ...]:
        payload = self._get(
            _ASSETS_URL, {"asset_class": "us_equity", "status": "active"}
        )
        if not isinstance(payload, list):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
        matches: dict[tuple[str, str], AlpacaAsset | None] = {}
        for raw in payload:
            item = _normalize(raw)
            if item is None or not item.symbol.startswith(prefix):
                continue
            if exchange is not None and item.exchange != exchange:
                continue
            key = (item.symbol, item.exchange)
            # Duplicate active entries for a canonical identity are ambiguous.
            matches[key] = None if key in matches else item
        return tuple(
            item for key in sorted(matches) if (item := matches[key]) is not None
        )

    def verify(self, symbol: str, exchange: str) -> AlpacaAsset | None:
        if not re.fullmatch(SYMBOL_PATTERN, symbol):
            return None
        payload = self._get(f"{_ASSETS_URL}/{quote(symbol, safe='')}", missing_ok=True)
        if payload is None:
            return None
        item = _normalize(payload)
        if item is None or (item.symbol, item.exchange) != (symbol, exchange):
            return None
        return item

    def _get(
        self,
        url: str,
        params: dict[str, str] | None = None,
        *,
        missing_ok: bool = False,
    ) -> object:
        headers = {
            "Accept": "application/json",
            "APCA-API-KEY-ID": self._api_key,
            "APCA-API-SECRET-KEY": self._api_secret,
        }
        try:
            with httpx.Client(
                transport=self._transport,
                timeout=_TIMEOUT_SECONDS,
                follow_redirects=False,
                trust_env=False,
            ) as client:
                deadline = monotonic() + _TIMEOUT_SECONDS
                request = client.build_request(
                    "GET", url, headers=headers, params=params
                )
                response = client.send(request, stream=True)
                try:
                    return self._read(response, deadline, missing_ok=missing_ok)
                finally:
                    response.close()
        except httpx.HTTPError:
            raise _error(ProviderErrorCode.PROVIDER_UNAVAILABLE) from None
        except (ValueError, RecursionError):
            raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE) from None

    @staticmethod
    def _read(response: httpx.Response, deadline: float, *, missing_ok: bool) -> object:
        status = response.status_code
        if status in {401, 403}:
            raise _error(ProviderErrorCode.AUTHENTICATION_FAILED)
        if status == 429:
            raise _error(ProviderErrorCode.RATE_LIMITED)
        if status == 404 and missing_ok:
            return None
        if status != 200:
            raise _error(ProviderErrorCode.PROVIDER_UNAVAILABLE)
        content = bytearray()
        for chunk in response.iter_bytes():
            if monotonic() >= deadline:
                raise _error(ProviderErrorCode.PROVIDER_UNAVAILABLE)
            if len(content) + len(chunk) > _MAX_PAYLOAD:
                raise _error(ProviderErrorCode.INVALID_PROVIDER_RESPONSE)
            content.extend(chunk)
        return json.loads(content)
