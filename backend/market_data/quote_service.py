"""Explicit-provider quote and fundamentals reads with normalized provenance."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal, overload
from django.conf import settings

from .import_job import verified_import_mapping
from .models import Instrument, ProviderMapping
from .provider import NotConfigured
from .provider_port import (
    Feed,
    FundamentalsProvider,
    ProviderError,
    ProviderErrorCode,
    QuoteProvider,
)
from .providers.alpaca import AlpacaStockHistoricalAdapter
from .providers.twelve_data import TwelveDataReadAdapter
from .service import observed_quota_backoff


class UnsupportedMarketRead(Exception):
    """The selected provider has no verified support for the requested read."""


def _mapping(instrument: Instrument, provider: str) -> ProviderMapping:
    mapping = verified_import_mapping(instrument, provider)
    if mapping is None:
        raise UnsupportedMarketRead
    return mapping


@overload
def provider_for(provider: str, operation: Literal["quote"]) -> QuoteProvider: ...


@overload
def provider_for(provider: str, operation: Literal["fundamentals"]) -> FundamentalsProvider: ...


def provider_for(provider: str, operation: str = "quote") -> QuoteProvider | FundamentalsProvider:
    if not settings.MARKET_DATA_PROVIDER_CONFIGURED.get(provider):
        raise NotConfigured(f"{provider} is not configured")
    feed = Feed.TWELVE_DATA if provider == "TWELVE_DATA" else Feed(settings.MARKET_DATA_ALPACA_FEED)
    delay = observed_quota_backoff(provider, feed)
    if delay:
        raise ProviderError(
            ProviderErrorCode.RATE_LIMITED,
            "Provider reported no remaining quota",
            retry_after_seconds=delay,
        )
    if provider == "ALPACA" and operation == "quote":
        return AlpacaStockHistoricalAdapter(
            api_key=settings.MARKET_DATA_ALPACA_API_KEY,
            api_secret=settings.MARKET_DATA_ALPACA_API_SECRET,
            feed=settings.MARKET_DATA_ALPACA_FEED,
        )
    if provider == "TWELVE_DATA" and operation in {"quote", "fundamentals"}:
        return TwelveDataReadAdapter(api_key=settings.MARKET_DATA_TWELVE_DATA_API_KEY)
    # Alpaca's approved MVP-1 capability matrix does not identify it as a
    # fundamentals source. Do not substitute or imply equivalent coverage.
    raise UnsupportedMarketRead


def quote_result(
    instrument: Instrument, provider_name: str, provider: QuoteProvider
) -> dict[str, object]:
    mapping = _mapping(instrument, provider_name)
    # Configuring SIP selects a requested feed, not proof of subscription.
    if provider_name == "ALPACA":
        if getattr(provider, "_feed", None) == Feed.SIP:
            capabilities = getattr(provider, "capabilities", lambda: ())()
            if not capabilities or Feed.SIP not in capabilities[0].feeds:
                raise UnsupportedMarketRead
    value = provider.quote(symbol=mapping.provider_symbol, venue=mapping.venue)
    if (
        value.provider.upper() != provider_name
        or value.symbol.upper() != mapping.provider_symbol.upper()
        or value.currency.upper() != instrument.currency.upper()
        or (provider_name == "TWELVE_DATA" and value.exchange != mapping.venue)
        or (provider_name == "ALPACA" and value.exchange and value.exchange != mapping.venue)
    ):
        raise UnsupportedMarketRead
    feed = value.feed
    if (provider_name == "TWELVE_DATA" and feed is not Feed.TWELVE_DATA) or (
        provider_name == "ALPACA" and feed not in {Feed.IEX, Feed.SIP}
    ):
        raise UnsupportedMarketRead
    bid = value.bid
    ask = value.ask
    return {
        "symbol": value.symbol,
        "price": format(value.price, "f") if isinstance(value.price, Decimal) else None,
        "currency": value.currency,
        "as_of": _utc(value.as_of),
        "source": provider_name,
        "provider_symbol": mapping.provider_symbol,
        "exchange": instrument.exchange,
        "provider_venue": mapping.venue,
        "feed": feed.value,
        "price_basis": "BID_ASK_MIDPOINT"
        if bid is not None and ask is not None
        else "PROVIDER_QUOTE",
        "bid": format(bid, "f") if isinstance(bid, Decimal) else None,
        "ask": format(ask, "f") if isinstance(ask, Decimal) else None,
        "delayed": value.delayed,
        "freshness": _freshness(value.as_of),
        "field_availability": {
            name: "AVAILABLE" if field is not None else "MISSING"
            for name, field in (("price", value.price), ("bid", bid), ("ask", ask))
        },
    }


def fundamentals_result(
    instrument: Instrument, provider_name: str, provider: FundamentalsProvider
) -> dict[str, object]:
    mapping = _mapping(instrument, provider_name)
    value = provider.fundamentals(
        symbol=mapping.provider_symbol, venue=mapping.venue, currency=instrument.currency
    )
    if (
        value.provider.upper() != provider_name
        or value.symbol.upper() != mapping.provider_symbol.upper()
        or value.currency.upper() != instrument.currency.upper()
        or (provider_name == "TWELVE_DATA" and value.feed is not Feed.TWELVE_DATA)
        or value.exchange != mapping.venue
    ):
        raise UnsupportedMarketRead
    fields = {"market_cap": "market_capitalization", "sector": "sector", "industry": "industry"}
    values = {
        output: (
            format(raw, "f") if isinstance((raw := value.values.get(source)), Decimal) else raw
        )
        for output, source in fields.items()
    }
    availability = {
        key: "AVAILABLE"
        if item is not None
        else ("UNSUPPORTED" if fields[key] in value.unsupported_fields else "MISSING")
        for key, item in values.items()
    }
    provenance = {
        key: {"source": provider_name, "endpoint": endpoint, "as_of": _utc(as_of)}
        for key, source in fields.items()
        if values[key] is not None
        for endpoint, as_of in (value.field_provenance.get(source, (None, value.as_of)),)
    }
    units = {
        key: value.units.get(fields[key], value.currency if key == "market_cap" else "")
        for key in fields
    }
    return {
        "symbol": value.symbol,
        "as_of": _utc(value.as_of),
        "source": provider_name,
        "provider_symbol": mapping.provider_symbol,
        "provider_venue": mapping.venue,
        "feed": value.feed.value,
        "exchange": instrument.exchange,
        "methodology": "PROVIDER_REPORTED_FUNDAMENTALS",
        "currency": value.currency,
        "values": values,
        "units": units,
        "freshness": _freshness(value.as_of),
        "field_availability": availability,
        "field_provenance": provenance,
    }


def _utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _freshness(as_of: datetime | None) -> str:
    if as_of is None:
        return "UNKNOWN"
    age = (datetime.now(timezone.utc) - as_of.astimezone(timezone.utc)).total_seconds()
    return "FRESH" if 0 <= age <= 900 else "STALE"
