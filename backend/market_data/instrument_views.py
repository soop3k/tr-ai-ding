"""Canonical Alpaca instrument discovery and fail-closed registration."""

from __future__ import annotations

import re
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import F, QuerySet
from django.utils.decorators import method_decorator
from django.utils import timezone
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.presentation import ContractAPIView, problem

from .models import Instrument, ProviderMapping
from .provider_port import ProviderError, ProviderErrorCode
from .providers.alpaca_assets import SYMBOL_PATTERN, AlpacaAsset, AlpacaAssetsAdapter

_SYMBOL = SYMBOL_PATTERN
_VENUE = r"[A-Za-z0-9]{2,8}"


def _verified_mappings() -> QuerySet[ProviderMapping]:
    return ProviderMapping.objects.select_related("instrument").filter(
        provider="ALPACA",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
        venue=F("instrument__exchange"),
        instrument__currency="USD",
        instrument__instrument_type__in=Instrument.InstrumentType.values,
    )


class _MappingConflict(Exception):
    """Registration must not overwrite an existing provider mapping."""


def _register_verified_mapping(asset: AlpacaAsset, requested_type: str) -> ProviderMapping | None:
    lookup = {"provider": "ALPACA", "provider_symbol": asset.symbol, "venue": asset.exchange}
    mappings = ProviderMapping.objects.select_related("instrument").filter(**lookup)
    try:
        with transaction.atomic():
            if mappings.exists() or requested_type != Instrument.InstrumentType.US_EQUITY:
                return (
                    _verified_mappings()
                    .filter(
                        **lookup,
                        instrument__instrument_type=requested_type,
                    )
                    .first()
                )

            item, _ = Instrument.objects.get_or_create(
                ticker=asset.symbol,
                exchange=asset.exchange,
                instrument_type=Instrument.InstrumentType.US_EQUITY,
                defaults={
                    "currency": "USD",
                    "name": asset.name,
                    "timezone": "America/New_York",
                },
            )
            if item.currency != "USD":
                raise _MappingConflict
            mapping, _ = ProviderMapping.objects.get_or_create(
                instrument=item,
                provider="ALPACA",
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
                raise _MappingConflict
            return mapping
    except _MappingConflict:
        return None


def _invalid_request() -> Response:
    return problem(
        kind="validation-error",
        title="Validation error",
        detail="Instrument query or identity is invalid.",
        http_status=400,
    )


def _asset_catalog() -> AlpacaAssetsAdapter:
    return AlpacaAssetsAdapter(
        settings.MARKET_DATA_ALPACA_API_KEY,
        settings.MARKET_DATA_ALPACA_API_SECRET,
    )


def _not_configured() -> Response:
    return problem(
        kind="provider-not-configured",
        title="Provider not configured",
        detail="The Alpaca data source is not configured.",
        http_status=503,
    )


def _provider_problem(error: ProviderError) -> Response:
    return problem(
        kind=error.code.value.lower().replace("_", "-"),
        title="Alpaca Assets unavailable",
        detail="Instrument metadata could not be verified.",
        http_status=429 if error.code == ProviderErrorCode.RATE_LIMITED else 503,
    )


class InstrumentSearchView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        params = request.query_params
        q = params.get("q", "").strip()
        venue = params.get("exchange")
        subtype = params.get("type")
        raw_limit = params.get("limit", "20")
        if (
            not re.fullmatch(_SYMBOL, q)
            or (venue is not None and not re.fullmatch(_VENUE, venue))
            or (subtype is not None and subtype not in Instrument.InstrumentType.values)
            or not re.fullmatch(r"[1-9][0-9]?", raw_limit)
            or int(raw_limit) > 50
        ):
            return _invalid_request()
        if not settings.MARKET_DATA_PROVIDER_CONFIGURED["ALPACA"]:
            return _not_configured()
        try:
            assets = _asset_catalog().search(q.upper(), exchange=venue.upper() if venue else None)
        except ProviderError as error:
            return _provider_problem(error)

        # Alpaca's us_equity class covers both stocks and ETFs. Only an
        # existing verified canonical mapping can supply the narrower type.
        mappings = _verified_mappings().filter(provider_symbol__startswith=q.upper())
        known = {
            (row.provider_symbol, row.venue): row.instrument.instrument_type for row in mappings
        }
        results = []
        for asset in assets:
            instrument_type = known.get(
                (asset.symbol, asset.exchange), Instrument.InstrumentType.US_EQUITY
            )
            if subtype is not None and instrument_type != subtype:
                continue
            results.append(
                {
                    "symbol": asset.symbol,
                    "exchange": asset.exchange,
                    "currency": "USD",
                    "type": instrument_type,
                    "name": asset.name,
                    "provider": "ALPACA",
                    "capability": "HISTORICAL_BARS",
                    "asset_class": asset.asset_class,
                    "status": asset.status,
                }
            )
            if len(results) >= int(raw_limit):
                break
        return Response({"results": results}, headers={"Cache-Control": "no-store"})


class RegisterInstrumentSerializer(serializers.Serializer[dict[str, Any]]):
    provider = serializers.ChoiceField(choices=("ALPACA",))
    provider_symbol = serializers.RegexField(rf"\A{_SYMBOL}\Z", max_length=32)
    exchange = serializers.RegexField(rf"\A{_VENUE}\Z", max_length=8)
    type = serializers.ChoiceField(choices=Instrument.InstrumentType.values)


@method_decorator(csrf_protect, name="dispatch")
class InstrumentRegisterView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request: Request) -> Response:
        if not isinstance(request.data, dict) or set(request.data) != {
            "provider",
            "provider_symbol",
            "exchange",
            "type",
        }:
            return _invalid_request()
        serializer = RegisterInstrumentSerializer(data=request.data)
        if not serializer.is_valid():
            return _invalid_request()
        values = serializer.validated_data
        if not settings.MARKET_DATA_PROVIDER_CONFIGURED["ALPACA"]:
            return _not_configured()
        symbol = values["provider_symbol"].upper()
        exchange = values["exchange"].upper()
        try:
            asset = _asset_catalog().verify(symbol, exchange)
        except ProviderError as error:
            return _provider_problem(error)
        mapping = _register_verified_mapping(asset, values["type"]) if asset is not None else None
        if mapping is None:
            return problem(
                kind="unsupported-capability",
                title="Unsupported capability",
                detail="The active Alpaca symbol, venue and canonical type could not be verified.",
                http_status=400,
            )
        item = mapping.instrument
        return Response(
            {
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
            },
            headers={"Cache-Control": "no-store"},
        )
