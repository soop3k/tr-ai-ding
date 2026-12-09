"""Bounded access to authoritative mappings already recorded by the application.

Alpaca historical bars do not independently attest listing venue or subtype.
A client-supplied identity therefore never creates a new mapping in MVP-1A.
"""

from __future__ import annotations

import re
from typing import Any

from django.db.models import F, Q, QuerySet
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.presentation import ContractAPIView, problem

from .models import Instrument, ProviderMapping

_SYMBOL = r"[A-Za-z0-9][A-Za-z0-9._/-]{0,31}"
_VENUE = r"[A-Za-z0-9]{2,8}"


def _verified_mappings() -> QuerySet[ProviderMapping]:
    return ProviderMapping.objects.select_related("instrument").filter(
        provider="ALPACA",
        verification_status=ProviderMapping.VerificationStatus.VERIFIED,
        venue=F("instrument__exchange"),
        instrument__currency="USD",
        instrument__instrument_type__in=Instrument.InstrumentType.values,
    )


def _invalid_request() -> Response:
    return problem(
        kind="validation-error",
        title="Validation error",
        detail="Instrument query or identity is invalid.",
        http_status=400,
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
        mappings = _verified_mappings().filter(
            Q(provider_symbol__startswith=q.upper()) | Q(instrument__ticker__startswith=q.upper())
        )
        if venue is not None:
            mappings = mappings.filter(venue=venue.upper())
        if subtype is not None:
            mappings = mappings.filter(instrument__instrument_type=subtype)
        matches = mappings.order_by("provider_symbol", "venue", "pk")[: int(raw_limit)]
        return Response(
            {
                "results": [
                    {
                        "symbol": row.provider_symbol,
                        "exchange": row.venue,
                        "currency": row.instrument.currency,
                        "type": row.instrument.instrument_type,
                        "name": row.instrument.name,
                        "provider": row.provider,
                        "capability": "HISTORICAL_BARS",
                    }
                    for row in matches
                ]
            },
            headers={"Cache-Control": "no-store"},
        )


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
        mapping = _verified_mappings().filter(
            provider_symbol=values["provider_symbol"].upper(),
            venue=values["exchange"].upper(),
            instrument__instrument_type=values["type"],
        ).first()
        if mapping is None:
            return problem(
                kind="unsupported-capability",
                title="Unsupported capability",
                detail="No verified Alpaca mapping matches the requested symbol, venue and type.",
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
