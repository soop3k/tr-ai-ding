"""MVP-2 local catalog, watchlist, and workspace read-side contracts."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.db.models import Prefetch, Q, Sum
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.presentation import ContractAPIView, _validation_errors, problem
from jobs.models import Job
from llm.models import Usage
from technical_analysis.indicators import Candle as IndicatorCandle, calculate, registry
from technical_analysis.models import AnalysisRun

from .models import AppSetting, Candle, Instrument, WatchlistEntry


def _limit(request: Request, default: int = 25, maximum: int = 100) -> int | None:
    raw = request.query_params.get("limit", str(default))
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if 1 <= value <= maximum else None


def _cursor(request: Request) -> int | None:
    raw = request.query_params.get("offset", "0")
    try:
        value = int(raw)
    except ValueError:
        return None
    return value if value >= 0 else None


def _instrument_payload(instrument: Instrument) -> dict[str, Any]:
    mappings = list(
        instrument.mappings.filter(verification_status="VERIFIED").values(
            "provider", "provider_symbol", "venue"
        )
    )
    return {
        "id": str(instrument.id),
        "ticker": instrument.ticker,
        "name": instrument.name,
        "exchange": instrument.exchange,
        "venue": instrument.exchange,
        "currency": instrument.currency,
        "type": instrument.instrument_type,
        "timezone": instrument.timezone,
        "mappings": mappings,
    }


class LocalInstrumentListView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def get(self, request: Request) -> Response:
        limit = _limit(request)
        offset = _cursor(request)
        if limit is None or offset is None:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="limit must be 1..100 and offset must be non-negative.",
                http_status=400,
            )
        query = request.query_params.get("q", "").strip()
        if len(query) > 64:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="q is too long.",
                http_status=400,
            )
        instruments = Instrument.objects.all()
        if query:
            instruments = instruments.filter(Q(ticker__icontains=query) | Q(name__icontains=query))
        for field in ("exchange", "currency", "instrument_type"):
            value = request.query_params.get(field) or request.query_params.get(
                "type" if field == "instrument_type" else field
            )
            if value:
                instruments = instruments.filter(**{field: value.upper()})
        rows = list(instruments.order_by("ticker", "exchange", "id")[offset : offset + limit + 1])
        return Response(
            {
                "results": [_instrument_payload(item) for item in rows[:limit]],
                "offset": offset,
                "limit": limit,
                "has_more": len(rows) > limit,
                "next_offset": offset + limit if len(rows) > limit else None,
            },
            headers={"Cache-Control": "no-store"},
        )


def _watchlist_payload(entry: WatchlistEntry) -> dict[str, Any]:
    instrument = entry.instrument
    recent = getattr(instrument, "watchlist_recent_candles", None)
    latest = recent[0] if recent else None
    previous = None
    if latest is not None:
        previous = next(
            (item for item in (recent or [])[1:] if item.interval == latest.interval), None
        )
    recent_runs = getattr(instrument, "watchlist_recent_runs", None) or []
    latest_run = recent_runs[0] if recent_runs else None
    change = None
    if latest is not None and previous is not None and previous.close:
        change = str((latest.close - previous.close) / previous.close * 100)
    return {
        "id": str(entry.id),
        "instrument": _instrument_payload(instrument),
        "monitor_mode": entry.monitor_mode,
        "price": str(latest.close) if latest is not None else None,
        "change_percent": change,
        "price_interval": latest.interval if latest is not None else None,
        "price_at": latest.open_time.isoformat() if latest is not None else None,
        "currency": latest.currency if latest is not None else instrument.currency,
        "provider": latest.provider if latest is not None else None,
        "feed": latest.feed if latest is not None else None,
        "stale": latest.stale if latest is not None else None,
        "rsi": None,
        "rvol": None,
        "indicator_interval": (
            latest_run.effective_config.get("interval") if latest_run is not None else None
        ),
        "last_analysis": (
            {
                "run_id": str(latest_run.id),
                "status": latest_run.status,
                "created_at": latest_run.created_at.isoformat(),
            }
            if latest_run is not None
            else None
        ),
    }


class WatchlistView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def get(self, request: Request) -> Response:
        limit = _limit(request)
        offset = _cursor(request)
        if limit is None or offset is None:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="limit must be 1..100 and offset must be non-negative.",
                http_status=400,
            )
        entries = (
            WatchlistEntry.objects.select_related("instrument")
            .prefetch_related(
                Prefetch(
                    "instrument__candles",
                    queryset=Candle.objects.order_by("-open_time", "-pk")[:2],
                    to_attr="watchlist_recent_candles",
                ),
                Prefetch(
                    "instrument__analysis_runs",
                    queryset=AnalysisRun.objects.order_by("-created_at")[:1],
                    to_attr="watchlist_recent_runs",
                ),
            )
            .order_by("created_at", "id")
        )
        rows = list(entries[offset : offset + limit + 1])
        return Response(
            {
                "results": [_watchlist_payload(item) for item in rows[:limit]],
                "offset": offset,
                "limit": limit,
                "has_more": len(rows) > limit,
                "next_offset": offset + limit if len(rows) > limit else None,
            },
            headers={"Cache-Control": "no-store"},
        )

    @method_decorator(csrf_protect)
    def post(self, request: Request) -> Response:
        serializer = WatchlistMutationSerializer(data=request.data)
        if not serializer.is_valid() or "instrument_id" not in serializer.validated_data:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The watchlist request is invalid.",
                http_status=400,
                errors=_validation_errors(serializer.errors),
            )
        instrument = Instrument.objects.filter(
            pk=serializer.validated_data["instrument_id"]
        ).first()
        if instrument is None:
            return problem(
                kind="instrument-not-found",
                title="Instrument not found",
                detail="The requested instrument does not exist.",
                http_status=404,
            )
        entry, created = WatchlistEntry.objects.get_or_create(
            instrument=instrument,
            defaults={
                "monitor_mode": serializer.validated_data.get(
                    "monitor_mode", WatchlistEntry.MonitorMode.FULL
                )
            },
        )
        if not created and "monitor_mode" in serializer.validated_data:
            entry.monitor_mode = serializer.validated_data["monitor_mode"]
            entry.save(update_fields=["monitor_mode", "updated_at"])
        return Response(
            _watchlist_payload(entry),
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            headers={"Cache-Control": "no-store"},
        )


class WatchlistMutationSerializer(serializers.Serializer[dict[str, Any]]):
    instrument_id = serializers.UUIDField(required=False)
    monitor_mode = serializers.ChoiceField(
        choices=WatchlistEntry.MonitorMode.values, required=False
    )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        if not attrs:
            raise serializers.ValidationError("At least one field is required.")
        return attrs


@method_decorator(csrf_protect, name="dispatch")
class WatchlistEntryView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def patch(self, request: Request, entry_id: UUID) -> Response:
        entry = WatchlistEntry.objects.select_related("instrument").filter(pk=entry_id).first()
        if entry is None:
            return problem(
                kind="not-found",
                title="Not found",
                detail="Watchlist entry not found.",
                http_status=404,
            )
        serializer = WatchlistMutationSerializer(data=request.data)
        if not serializer.is_valid() or "monitor_mode" not in serializer.validated_data:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="monitor_mode is required.",
                http_status=400,
            )
        entry.monitor_mode = serializer.validated_data["monitor_mode"]
        entry.save(update_fields=["monitor_mode", "updated_at"])
        return Response(_watchlist_payload(entry), headers={"Cache-Control": "no-store"})

    def delete(self, request: Request, entry_id: UUID) -> Response:
        del request
        deleted, _ = WatchlistEntry.objects.filter(pk=entry_id).delete()
        if not deleted:
            return problem(
                kind="not-found",
                title="Not found",
                detail="Watchlist entry not found.",
                http_status=404,
            )
        return Response(status=status.HTTP_204_NO_CONTENT)


class SettingsView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def get(self, request: Request) -> Response:
        del request
        setting, _ = AppSetting.objects.get_or_create(
            key="default", defaults={"values": _defaults()}
        )
        return Response(
            {"version": setting.version, "values": setting.values},
            headers={"Cache-Control": "no-store"},
        )

    @method_decorator(csrf_protect)
    def patch(self, request: Request) -> Response:
        if not isinstance(request.data, dict) or set(request.data) - {"values", "version"}:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Only values and version are accepted.",
                http_status=400,
            )
        values = request.data.get("values", request.data)
        if not isinstance(values, dict):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="values must be an object.",
                http_status=400,
            )
        try:
            normalized = _validate_settings(values)
        except ValueError as exc:
            return problem(
                kind="validation-error", title="Validation error", detail=str(exc), http_status=400
            )
        setting, _ = AppSetting.objects.get_or_create(
            key="default", defaults={"values": _defaults()}
        )
        expected = request.data.get("version")
        if expected is not None and expected != setting.version:
            return problem(
                kind="conflict",
                title="Settings changed",
                detail="Reload settings before saving.",
                http_status=409,
            )
        setting.values = {**_defaults(), **setting.values, **normalized}
        setting.version += 1
        setting.save(update_fields=["values", "version", "updated_at"])
        return Response(
            {"version": setting.version, "values": setting.values},
            headers={"Cache-Control": "no-store"},
        )


def _defaults() -> dict[str, Any]:
    return {
        "preset": "INTRADAY",
        "main_interval": "5m",
        "main_history_days": 30,
        "confirmation_interval": "1h",
        "confirmation_history_days": 60,
        "monitor_mode": "FULL",
        "last_instrument_id": None,
        "layers": {
            "main": ["ema20", "ema50", "support_resistance", "volume"],
            "confirmation": ["ema20", "ema50", "support_resistance", "volume"],
        },
    }


def _validate_settings(values: dict[str, Any]) -> dict[str, Any]:
    allowed = set(_defaults())
    if set(values) - allowed:
        raise ValueError("Unsupported setting.")
    intervals = {"5m", "15m", "1h", "1D"}
    for key in ("main_interval", "confirmation_interval"):
        if key in values and values[key] not in intervals:
            raise ValueError(f"{key} is unsupported.")
    for key in ("main_history_days", "confirmation_history_days"):
        if key in values and (type(values[key]) is not int or not 1 <= values[key] <= 1827):
            raise ValueError(f"{key} must be between 1 and 1827.")
    if "preset" in values and values["preset"] not in {"INTRADAY", "SWING"}:
        raise ValueError("preset is unsupported.")
    if "monitor_mode" in values and values["monitor_mode"] not in WatchlistEntry.MonitorMode.values:
        raise ValueError("monitor_mode is unsupported.")
    if "last_instrument_id" in values and values["last_instrument_id"] is not None:
        try:
            UUID(str(values["last_instrument_id"]))
        except ValueError as exc:
            raise ValueError("last_instrument_id is invalid.") from exc
    if "layers" in values:
        layers = values["layers"]
        if not isinstance(layers, dict) or set(layers) - {"main", "confirmation"}:
            raise ValueError("layers must contain main and confirmation only.")
        allowed_layers = {
            "ema20",
            "ema50",
            "sma20",
            "sma50",
            "rsi",
            "macd",
            "atr",
            "volume",
            "rvol",
            "support_resistance",
        }
        if any(
            not isinstance(items, list) or not set(items) <= allowed_layers
            for items in layers.values()
        ):
            raise ValueError("layers contains an unsupported indicator.")
    return values


class DashboardView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def get(self, request: Request) -> Response:
        del request
        today = timezone.localdate()
        active = Job.objects.filter(status__in={"PENDING", "RUNNING", "RETRYING"})
        observed = (
            WatchlistEntry.objects.select_related("instrument")
            .prefetch_related(
                Prefetch(
                    "instrument__candles",
                    queryset=Candle.objects.order_by("-open_time", "-pk")[:2],
                    to_attr="watchlist_recent_candles",
                ),
                Prefetch(
                    "instrument__analysis_runs",
                    queryset=AnalysisRun.objects.order_by("-created_at")[:1],
                    to_attr="watchlist_recent_runs",
                ),
            )
            .order_by("created_at", "id")[:8]
        )
        recent_runs = AnalysisRun.objects.select_related("instrument").order_by("-created_at")[:8]
        failed = Job.objects.filter(status__in={"FAILED", "INTERRUPTED"}).order_by("-updated_at")[
            :8
        ]
        cost = Usage.objects.filter(status=Usage.State.CHARGED, created_at__date=today).aggregate(
            value=Sum("settled_usd")
        )["value"]
        return Response(
            {
                "observed": WatchlistEntry.objects.count(),
                "observed_instruments": [
                    {
                        "id": item.instrument.id,
                        "ticker": item.instrument.ticker,
                        "name": item.instrument.name,
                        "price": payload["price"],
                        "currency": payload["currency"],
                        "change_percent": payload["change_percent"],
                        "stale": payload["stale"],
                        "last_analysis": payload["last_analysis"],
                    }
                    for item in observed
                    for payload in [_watchlist_payload(item)]
                ],
                "analyses_today": AnalysisRun.objects.filter(created_at__date=today).count(),
                "stale_data": Candle.objects.filter(stale=True)
                .values("instrument_id")
                .distinct()
                .count(),
                "ai_cost_today": str(cost) if cost is not None else None,
                "active_jobs": [
                    {
                        "id": str(job.id),
                        "type": job.job_type,
                        "status": job.status,
                        "progress": job.progress,
                    }
                    for job in active[:20]
                ],
                "recent_analyses": [
                    {
                        "id": str(run.id),
                        "ticker": run.instrument.ticker,
                        "status": run.status,
                        "created_at": run.created_at.isoformat(),
                    }
                    for run in recent_runs
                ],
                "errors": [
                    {
                        "id": str(job.id),
                        "type": job.job_type,
                        "status": job.status,
                        "message": job.error_message,
                    }
                    for job in failed
                ],
            },
            headers={"Cache-Control": "no-store"},
        )


class TechnicalPreviewView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def get(self, request: Request) -> Response:
        try:
            instrument_id = UUID(request.query_params["instrument_id"])
            interval = request.query_params["interval"]
            indicator = request.query_params.get("indicator", "ema")
            limit = int(request.query_params.get("limit", "500"))
        except (KeyError, ValueError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="instrument_id, interval, and limit are invalid.",
                http_status=400,
            )
        if (
            interval not in {"5m", "15m", "1h", "1D"}
            or indicator not in registry
            or not 1 <= limit <= 500
        ):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The preview parameters are unsupported.",
                http_status=400,
            )
        rows = list(
            Candle.objects.filter(
                instrument_id=instrument_id, interval=interval, is_closed=True
            ).order_by("-open_time", "-pk")[:limit]
        )
        rows.reverse()
        if not rows:
            return Response(
                {
                    "status": "unavailable",
                    "values": [],
                    "indicator": indicator,
                    "interval": interval,
                },
                headers={"Cache-Control": "no-store"},
            )
        try:
            result = calculate(
                indicator,
                [
                    IndicatorCandle(row.open_time, row.high, row.low, row.close, row.volume)
                    for row in rows
                ],
            )
        except ValueError as exc:
            return problem(
                kind="validation-error", title="Validation error", detail=str(exc), http_status=400
            )
        return Response(
            {
                "status": result.status,
                "indicator": result.key,
                "interval": interval,
                "algorithm_version": result.algorithm_version,
                "parameters": result.parameters,
                "unit": result.unit,
                "warmup": len(rows) - len(result.values),
                "values": [
                    {
                        "timestamp": point.timestamp.isoformat(),
                        "value": str(point.value) if point.value is not None else None,
                        "components": {
                            key: value.isoformat()
                            if hasattr(value, "isoformat")
                            else str(value)
                            if value is not None
                            else None
                            for key, value in point.components.items()
                        },
                    }
                    for point in result.values
                ],
                "provenance": {
                    "provider": rows[-1].provider,
                    "feed": rows[-1].feed,
                    "adjustment": rows[-1].adjustment,
                    "currency": rows[-1].currency,
                },
            },
            headers={"Cache-Control": "no-store"},
        )
