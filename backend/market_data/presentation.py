from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import UUID
from typing import Any

from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from jobs.presentation import ContractAPIView, problem

from .models import Candle, ImportRun, Instrument


_PROVIDERS: dict[str, dict[str, str]] = {
    "ALPACA": {"name": "Alpaca Markets", "role": "primary"},
    "TWELVE_DATA": {"name": "Twelve Data", "role": "optional"},
}


def _source(provider: str) -> dict[str, Any]:
    metadata = _PROVIDERS[provider]
    configured = settings.MARKET_DATA_PROVIDER_CONFIGURED[provider]
    return {
        "id": provider,
        "name": metadata["name"],
        "role": (
            "primary" if provider == settings.MARKET_DATA_PRIMARY_PROVIDER else metadata["role"]
        ),
        "status": "CONFIGURED" if configured else "NOT_CONFIGURED",
        "configured": configured,
        "primary": provider == settings.MARKET_DATA_PRIMARY_PROVIDER,
    }


class SourceListView(APIView):
    authentication_classes: tuple = ()
    permission_classes: tuple = ()

    def get(self, request: Request) -> Response:
        del request
        response = Response(
            {
                "primary": settings.MARKET_DATA_PRIMARY_PROVIDER,
                "sources": [_source(provider) for provider in _PROVIDERS],
            }
        )
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class SourceTestView(APIView):
    authentication_classes: tuple = ()
    permission_classes: tuple = ()

    def post(self, request: Request, source_id: str) -> Response:
        del request
        provider = source_id.upper()
        if provider not in _PROVIDERS:
            return Response(
                {
                    "type": "urn:traiding:error:validation-error",
                    "title": "Validation error",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "detail": "Unsupported market-data provider.",
                    "errors": [
                        {
                            "field": "source_id",
                            "code": "invalid_choice",
                            "message": "Unsupported market-data provider.",
                        }
                    ],
                },
                status=status.HTTP_400_BAD_REQUEST,
                content_type="application/problem+json",
            )
        result = _source(provider)
        result["tested"] = True
        result["test_status"] = "READY" if result["configured"] else "NOT_CONFIGURED"
        response = Response(result)
        response["Cache-Control"] = "no-store"
        return response


def _iso(value: datetime | None) -> str | None:
    return value.isoformat().replace("+00:00", "Z") if value else None


def _import_payload(run: ImportRun) -> dict[str, Any]:
    return {
        "id": str(run.id),
        "job_id": str(run.job_id),
        "instrument_id": str(run.instrument_id),
        "status": run.status,
        "interval": run.interval,
        "requested_from": _iso(run.requested_from),
        "requested_to": _iso(run.requested_to),
        "actual_from": _iso(run.actual_from),
        "actual_to": _iso(run.actual_to),
        "inserted_count": run.inserted_count,
        "updated_count": run.updated_count,
        "missing_count": run.missing_count,
        "selected_route": run.selected_route,
        "issues": run.issues,
        "created_at": _iso(run.created_at),
        "started_at": _iso(run.started_at),
        "finished_at": _iso(run.finished_at),
    }


class ImportStatusView(ContractAPIView):
    authentication_classes: tuple = ()
    permission_classes: tuple = ()

    def get(self, request: Request, import_id: UUID) -> Response:
        del request
        run = ImportRun.objects.filter(pk=import_id).first()
        if run is None:
            return problem(
                kind="import-not-found",
                title="Import not found",
                detail="The requested import does not exist.",
                http_status=status.HTTP_404_NOT_FOUND,
            )
        response = Response(_import_payload(run))
        response["Cache-Control"] = "no-store"
        return response


class CandleListView(ContractAPIView):
    authentication_classes: tuple = ()
    permission_classes: tuple = ()
    max_range = timedelta(days=366)
    max_limit = 500

    def get(self, request: Request, instrument_id: UUID) -> Response:
        instrument = Instrument.objects.filter(pk=instrument_id).first()
        if instrument is None:
            return problem(
                kind="instrument-not-found",
                title="Instrument not found",
                detail="The requested instrument does not exist.",
                http_status=status.HTTP_404_NOT_FOUND,
            )
        interval = str(request.query_params.get("interval", "")).strip()
        if not interval:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The interval query parameter is required.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            limit = min(int(request.query_params.get("limit", "100")), self.max_limit)
            if limit < 1:
                raise ValueError
            start = _parse_datetime(request.query_params.get("from"))
            end = _parse_datetime(request.query_params.get("to"))
            if start and end and (start >= end or end - start > self.max_range):
                raise ValueError
        except (TypeError, ValueError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Candle range, interval or limit is invalid or exceeds the bounded range.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        candles = Candle.objects.filter(instrument=instrument, interval=interval)
        if start:
            candles = candles.filter(open_time__gte=start)
        if end:
            candles = candles.filter(open_time__lt=end)
        rows = list(candles.order_by("open_time")[:limit])
        data = [
            {
                "id": candle.id,
                "instrument_id": str(instrument.id),
                "interval": candle.interval,
                "open_time": _iso(candle.open_time),
                "close_time": _iso(candle.close_time),
                "open": str(candle.open),
                "high": str(candle.high),
                "low": str(candle.low),
                "close": str(candle.close),
                "volume": str(candle.volume) if candle.volume is not None else None,
                "currency": candle.currency,
                "price_basis": candle.price_basis,
                "provider": candle.provider,
                "provider_symbol": candle.provider_symbol,
                "feed": candle.feed,
                "adjustment": candle.adjustment,
                "delayed": candle.delayed,
                "stale": candle.stale,
                "fetched_at": _iso(candle.fetched_at),
                "is_closed": candle.is_closed,
                "quality_flags": candle.quality_flags,
            }
            for candle in rows
        ]
        response = Response(
            {"instrument": str(instrument.id), "interval": interval, "candles": data}
        )
        response["Cache-Control"] = "no-store"
        return response


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError
    return parsed.astimezone(timezone.utc)
