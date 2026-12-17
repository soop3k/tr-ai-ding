"""Bounded instrument discovery and explicit, idempotent registration."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import replace
from datetime import timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, Q, QuerySet
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.presentation import ContractAPIView, problem

from .models import Instrument, InstrumentMutation, ProviderMapping
from .provider_port import (
    Adjustment,
    DataRequest,
    Feed,
    Instrument as CanonicalInstrument,
    InstrumentType,
    Interval,
    ProviderError,
    ProviderErrorCode,
)
from .providers.alpaca import AlpacaStockHistoricalAdapter
from .providers.twelve_data import SYMBOL_PATTERN, DiscoveredInstrument, TwelveDataReadAdapter
from .service import observed_quota_backoff
from .twelve_capability import canonical_twelve_exchange

_VENUE = r"[A-Za-z0-9]{2,8}"
_QUERY = r"[A-Za-z0-9][A-Za-z0-9 .&'_-]{0,31}"
_PROVIDERS = ("ALPACA", "TWELVE_DATA")
_ALPACA_US_VENUES = {
    "ARCX",
    "BATS",
    "IEXG",
    "XASE",
    "XBOS",
    "XNAS",
    "XNYS",
    "XPHL",
}


def _verified_mappings(provider: str) -> QuerySet[ProviderMapping]:
    mappings = ProviderMapping.objects.select_related("instrument").filter(
        provider=provider,
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
    )
    return mappings.filter(venue=F("instrument__exchange")) if provider == "ALPACA" else mappings


@lru_cache(maxsize=4)
def _configured_alpaca_listings(raw: str) -> tuple[DiscoveredInstrument, ...]:
    try:
        rows = json.loads(raw)
        if not isinstance(rows, list) or len(rows) > 200:
            raise ValueError
        assets = []
        for item in rows:
            asset = DiscoveredInstrument(
                item["symbol"].upper(),
                item["name"].strip(),
                item["exchange"].upper(),
                item["currency"].upper(),
                item["timezone"],
                InstrumentType(item["instrument_type"]),
            )
            CanonicalInstrument(
                asset.symbol, asset.exchange, asset.instrument_type, asset.currency, asset.timezone
            )
            ZoneInfo(asset.timezone)
            if not 1 <= len(asset.name) <= 200:
                raise ValueError
            assets.append(asset)
        return tuple(assets)
    except (AttributeError, KeyError, TypeError, ValueError):
        raise ProviderError(
            ProviderErrorCode.INVALID_PROVIDER_RESPONSE, "Invalid Alpaca listing configuration"
        ) from None


def _alpaca_listing_matches(
    candidates: tuple[DiscoveredInstrument, ...],
    query: str,
    venue: str | None,
    subtype: str | None,
) -> tuple[DiscoveredInstrument, ...]:
    matches: dict[tuple[str, str], DiscoveredInstrument] = {}
    ambiguous = set()
    for asset in candidates:
        if asset.currency != "USD" or asset.instrument_type not in {
            InstrumentType.STOCK,
            InstrumentType.ETF,
            InstrumentType.US_EQUITY,
        }:
            continue
        exchange = canonical_twelve_exchange(
            asset.exchange, asset.currency, asset.instrument_type.value, asset.timezone
        )
        if exchange not in _ALPACA_US_VENUES or (venue and exchange != venue.upper()):
            continue
        if subtype and asset.instrument_type.value != subtype:
            continue
        if not (
            asset.symbol.startswith(query.upper()) or query.casefold() in asset.name.casefold()
        ):
            continue
        identity = (asset.symbol, exchange)
        match = replace(asset, exchange=exchange)
        previous = matches.get(identity)
        if previous is not None and (
            previous.instrument_type != match.instrument_type or previous.timezone != match.timezone
        ):
            ambiguous.add(identity)
        matches.setdefault(identity, match)
    return tuple(match for identity, match in matches.items() if identity not in ambiguous)


def _alpaca_market_data() -> AlpacaStockHistoricalAdapter:
    return AlpacaStockHistoricalAdapter(
        api_key=settings.MARKET_DATA_ALPACA_API_KEY,
        api_secret=settings.MARKET_DATA_ALPACA_API_SECRET,
        feed=settings.MARKET_DATA_ALPACA_FEED,
        max_pages=1,
    )


def _verify_alpaca_market_data(asset: DiscoveredInstrument) -> None:
    end = timezone.now() - timedelta(days=1)
    feed = Feed(settings.MARKET_DATA_ALPACA_FEED)
    _require_remaining_quota("ALPACA", feed)
    result = _alpaca_market_data().historical_bars(
        DataRequest(
            CanonicalInstrument(
                asset.symbol, asset.exchange, asset.instrument_type, asset.currency, asset.timezone
            ),
            Interval.DAY,
            end - timedelta(days=14),
            end,
            feed,
            Adjustment.RAW,
            limit=1,
        )
    )
    if (
        not result.candles
        or result.provenance.provider.upper() != "ALPACA"
        or result.provenance.provider_symbol != asset.symbol
        or result.provenance.feed != feed
        or result.provenance.adjustment != Adjustment.RAW
    ):
        raise ProviderError(
            ProviderErrorCode.UNSUPPORTED_CAPABILITY, "Alpaca listing is not available"
        )


def _register_verified_mapping(
    asset: DiscoveredInstrument, provider: str
) -> ProviderMapping | None:
    lookup = {"provider": provider, "provider_symbol": asset.symbol, "venue": asset.exchange}
    canonical_exchange = (
        canonical_twelve_exchange(
            asset.exchange,
            asset.currency,
            asset.instrument_type.value,
            asset.timezone,
        )
        if provider == "TWELVE_DATA"
        else asset.exchange
    )
    try:
        with transaction.atomic():
            existing = _verified_mappings(provider).filter(**lookup).first()
            if existing is not None:
                item = existing.instrument
                return (
                    existing
                    if (item.currency, item.instrument_type, item.timezone)
                    == (asset.currency, asset.instrument_type.value, asset.timezone)
                    and item.exchange in {canonical_exchange, asset.exchange}
                    else None
                )
            if ProviderMapping.objects.filter(**lookup).exists():
                return None

            if Instrument.objects.filter(
                ticker=asset.symbol,
                exchange=canonical_exchange,
                instrument_type=Instrument.InstrumentType.US_EQUITY,
            ).exists():
                # Do not silently reclassify an older ambiguous canonical identity.
                return None
            item, _ = Instrument.objects.get_or_create(
                ticker=asset.symbol,
                exchange=canonical_exchange,
                instrument_type=asset.instrument_type.value,
                defaults={
                    "currency": asset.currency,
                    "name": asset.name,
                    "timezone": asset.timezone,
                },
            )
            if (item.currency, item.timezone) != (asset.currency, asset.timezone):
                return None
            mapping, _ = ProviderMapping.objects.get_or_create(
                instrument=item,
                provider=provider,
                venue=asset.exchange,
                defaults={
                    "provider_symbol": asset.symbol,
                    "verification_status": ProviderMapping.VerificationStatus.VERIFIED,
                    "verified_at": timezone.now(),
                },
            )
            if (
                mapping.provider_symbol != asset.symbol
                or mapping.verification_status != ProviderMapping.VerificationStatus.VERIFIED
            ):
                return None
            return mapping
    except IntegrityError:
        # A conflicting identity created concurrently is not safe to substitute.
        return None


def _invalid_request() -> Response:
    return problem(
        kind="validation-error",
        title="Validation error",
        detail="Instrument query or identity is invalid.",
        http_status=400,
    )


def _twelve_catalog() -> TwelveDataReadAdapter:
    return TwelveDataReadAdapter(api_key=settings.MARKET_DATA_TWELVE_DATA_API_KEY)


def _require_remaining_quota(provider: str, feed: Feed) -> None:
    delay = observed_quota_backoff(provider, feed)
    if delay:
        raise ProviderError(
            ProviderErrorCode.RATE_LIMITED,
            "Provider reported no remaining quota",
            retry_after_seconds=delay,
        )


def _search_twelve(query: str) -> tuple[DiscoveredInstrument, ...]:
    _require_remaining_quota("TWELVE_DATA", Feed.TWELVE_DATA)
    return _twelve_catalog().search(query)


def _configured_alpaca_matches(
    query: str, venue: str | None, subtype: str | None
) -> tuple[DiscoveredInstrument, ...]:
    return _alpaca_listing_matches(
        _configured_alpaca_listings(settings.MARKET_DATA_ALPACA_LISTINGS), query, venue, subtype
    )


def _not_configured() -> Response:
    return problem(
        kind="provider-not-configured",
        title="Provider not configured",
        detail="The selected market-data source is not configured.",
        http_status=503,
    )


def _provider_problem(error: ProviderError) -> Response:
    response = problem(
        kind=error.code.value.lower().replace("_", "-"),
        title="Instrument discovery unavailable",
        detail="Instrument metadata could not be verified.",
        http_status=429 if error.code == ProviderErrorCode.RATE_LIMITED else 503,
    )
    if error.code is ProviderErrorCode.RATE_LIMITED and error.retry_after_seconds is not None:
        response["Retry-After"] = str(error.retry_after_seconds)
    return response


def _match_payload(
    *,
    symbol: str,
    exchange: str,
    currency: str,
    subtype: str,
    name: str,
    provider: str,
    verified_bars: bool = False,
) -> dict[str, str]:
    return {
        "symbol": symbol,
        "exchange": exchange,
        "currency": currency,
        "type": subtype,
        "name": name,
        "provider": provider,
        "capability": "HISTORICAL_BARS" if verified_bars else "DISCOVERY_ONLY",
        "asset_class": "us_equity" if provider == "ALPACA" else "equity",
        "status": "active" if verified_bars else "discovered",
    }


class InstrumentSearchView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        params = request.query_params
        q = params.get("q", "").strip()
        venue = params.get("exchange")
        subtype = params.get("type")
        provider = params.get("provider")
        raw_limit = params.get("limit", "20")
        if (
            not re.fullmatch(_QUERY, q)
            or (venue is not None and not re.fullmatch(_VENUE, venue))
            or (subtype is not None and subtype not in Instrument.InstrumentType.values)
            or (provider is not None and provider not in _PROVIDERS)
            or not re.fullmatch(r"[1-9][0-9]?", raw_limit)
            or int(raw_limit) > 50
        ):
            return _invalid_request()
        limit = int(raw_limit)
        results: list[dict[str, str]] = []
        twelve_assets: tuple[DiscoveredInstrument, ...] | None = None
        configured = settings.MARKET_DATA_PROVIDER_CONFIGURED
        if provider == "ALPACA" and not configured.get("ALPACA"):
            return _not_configured()
        if configured.get("ALPACA") and provider != "TWELVE_DATA":
            local = _verified_mappings("ALPACA").filter(
                Q(provider_symbol__istartswith=q) | Q(instrument__name__icontains=q),
                instrument__currency="USD",
            )
            if venue is not None:
                local = local.filter(venue=venue.upper())
            if subtype is not None:
                local = local.filter(instrument__instrument_type=subtype)
            results.extend(
                _match_payload(
                    symbol=item.provider_symbol,
                    exchange=item.venue,
                    currency=item.instrument.currency,
                    subtype=item.instrument.instrument_type,
                    name=item.instrument.name,
                    provider=item.provider,
                    verified_bars=True,
                )
                for item in local.order_by("provider_symbol", "venue")[:limit]
            )
            found = {(item["symbol"], item["exchange"]) for item in results}
            try:
                matches = _configured_alpaca_matches(q, venue, subtype)
                if not results and not matches and configured.get("TWELVE_DATA"):
                    twelve_assets = _search_twelve(q)
                    matches = _alpaca_listing_matches(twelve_assets, q, venue, subtype)
            except ProviderError as error:
                if not results:
                    return _provider_problem(error)
                matches = ()
            results.extend(
                _match_payload(
                    symbol=asset.symbol,
                    exchange=asset.exchange,
                    currency=asset.currency,
                    subtype=asset.instrument_type.value,
                    name=asset.name,
                    provider="ALPACA",
                )
                for asset in matches
                if (asset.symbol, asset.exchange) not in found
            )

        if provider == "TWELVE_DATA" or (
            provider is None and not results and configured.get("TWELVE_DATA")
        ):
            if not configured.get("TWELVE_DATA"):
                return _not_configured()
            try:
                assets = _search_twelve(q) if twelve_assets is None else twelve_assets
            except ProviderError as error:
                return _provider_problem(error)
            results.extend(
                _match_payload(
                    symbol=asset.symbol,
                    exchange=asset.exchange,
                    currency=asset.currency,
                    subtype=asset.instrument_type.value,
                    name=asset.name,
                    provider="TWELVE_DATA",
                )
                for asset in assets
                if (venue is None or asset.exchange == venue.upper())
                and (subtype is None or asset.instrument_type.value == subtype)
            )
        elif provider is None and not configured.get("ALPACA"):
            return _not_configured()
        return Response({"results": results[:limit]}, headers={"Cache-Control": "no-store"})


class RegisterInstrumentSerializer(serializers.Serializer[dict[str, Any]]):
    provider = serializers.ChoiceField(choices=_PROVIDERS)
    provider_symbol = serializers.RegexField(rf"\A{SYMBOL_PATTERN}\Z", max_length=32)
    exchange = serializers.RegexField(rf"\A{_VENUE}\Z", max_length=8)
    type = serializers.ChoiceField(choices=Instrument.InstrumentType.values)
    currency = serializers.RegexField(r"\A[A-Z]{3}\Z", max_length=3, required=False)


def _replayed_registration(key: UUID, digest: str) -> Response | None:
    mutation = InstrumentMutation.objects.filter(pk=key).first()
    if mutation is None:
        return None
    if mutation.request_hash != digest:
        return problem(
            kind="idempotency-conflict",
            title="Idempotency conflict",
            detail="The Idempotency-Key was already used with a different instrument identity.",
            http_status=409,
        )
    return Response(mutation.response, headers={"Cache-Control": "no-store"})


@method_decorator(csrf_protect, name="dispatch")
class InstrumentRegisterView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        from .workspace import LocalInstrumentListView

        return LocalInstrumentListView.as_view()(request._request)

    def post(self, request: Request) -> Response:
        try:
            key = UUID(request.headers.get("Idempotency-Key", ""))
        except ValueError:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key must be a UUID.",
                http_status=400,
            )
        if not isinstance(request.data, dict) or not set(request.data) <= {
            "provider",
            "provider_symbol",
            "exchange",
            "type",
            "currency",
        }:
            return _invalid_request()
        serializer = RegisterInstrumentSerializer(data=request.data)
        if not serializer.is_valid():
            return _invalid_request()
        values = serializer.validated_data
        provider = values["provider"]
        symbol = values["provider_symbol"].upper()
        exchange = values["exchange"].upper()
        requested_type = values["type"]
        currency = values.get("currency", "USD" if provider == "ALPACA" else None)
        if currency is None:
            return _invalid_request()
        digest = hashlib.sha256(
            json.dumps(
                [provider, symbol, exchange, currency, requested_type], separators=(",", ":")
            ).encode()
        ).hexdigest()
        replay = _replayed_registration(key, digest)
        if replay is not None:
            return replay
        if not settings.MARKET_DATA_PROVIDER_CONFIGURED.get(provider):
            return _not_configured()

        mapping, asset = None, None
        try:
            if provider == "ALPACA":
                mapping = (
                    _verified_mappings(provider)
                    .filter(
                        provider_symbol=symbol,
                        venue=exchange,
                        instrument__instrument_type=requested_type,
                        instrument__currency=currency,
                    )
                    .first()
                )
                if (
                    mapping is None
                    and not ProviderMapping.objects.filter(
                        provider=provider,
                        provider_symbol=symbol,
                        venue=exchange,
                    ).exists()
                ):
                    candidates = _configured_alpaca_matches(symbol, exchange, requested_type)
                    if not any(item.symbol == symbol for item in candidates) and (
                        settings.MARKET_DATA_PROVIDER_CONFIGURED.get("TWELVE_DATA")
                    ):
                        candidates = _alpaca_listing_matches(
                            _search_twelve(symbol), symbol, exchange, requested_type
                        )
                    asset = next(
                        (
                            item
                            for item in candidates
                            if (item.symbol, item.currency) == (symbol, currency)
                        ),
                        None,
                    )
                    if asset is not None:
                        _verify_alpaca_market_data(asset)
            else:
                twelve_candidates = [
                    asset
                    for asset in _search_twelve(symbol)
                    if (asset.symbol, asset.exchange, asset.currency, asset.instrument_type.value)
                    == (symbol, exchange, currency, requested_type)
                ]
                asset = twelve_candidates[0] if len(twelve_candidates) == 1 else None
        except ProviderError as error:
            return _provider_problem(error)

        try:
            with transaction.atomic():
                replay = _replayed_registration(key, digest)
                if replay is not None:
                    return replay
                if mapping is None and asset is not None:
                    mapping = _register_verified_mapping(asset, provider)
                if mapping is not None:
                    item = mapping.instrument
                    response = {
                        "id": str(item.pk),
                        "ticker": item.ticker,
                        "name": item.name,
                        "exchange": item.exchange,
                        "currency": item.currency,
                        "type": item.instrument_type,
                        "timezone": item.timezone,
                        "provider_mapping": {
                            "provider": mapping.provider,
                            "provider_symbol": mapping.provider_symbol,
                            "venue": mapping.venue,
                        },
                    }
                    InstrumentMutation.objects.create(
                        key=key,
                        request_hash=digest,
                        response=response,
                        instrument=item,
                    )
                    return Response(response, headers={"Cache-Control": "no-store"})
        except IntegrityError:
            replay = _replayed_registration(key, digest)
            if replay is not None:
                return replay
            raise
        return problem(
            kind="unsupported-capability",
            title="Unsupported capability",
            detail="The selected symbol, venue, currency and type could not be verified.",
            http_status=400,
        )
