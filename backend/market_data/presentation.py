from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from django.conf import settings
from django.db.models import Q
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.application import accept_source_test
from jobs.models import Job
from jobs.presentation import ContractAPIView, problem

from .models import Candle, ImportRun, Instrument, SourceStatus
from .provider_port import MAX_RANGE, Adjustment, Feed, InstrumentType, Interval, ProviderErrorCode


_PROVIDERS: dict[str, dict[str, str]] = {
    "ALPACA": {"name": "Alpaca Markets", "role": "primary"},
    "TWELVE_DATA": {"name": "Twelve Data", "role": "optional"},
}
_SOURCE_STATUS_MAX_AGE = timedelta(hours=24)


def _source(provider: str) -> dict[str, Any]:
    metadata = _PROVIDERS[provider]
    configured = settings.MARKET_DATA_PROVIDER_CONFIGURED[provider]
    result: dict[str, Any] = {
        "id": provider,
        "name": metadata["name"],
        "role": (
            "primary" if provider == settings.MARKET_DATA_PRIMARY_PROVIDER else metadata["role"]
        ),
        "status": "CONFIGURED" if configured else "NOT_CONFIGURED",
        "configured": configured,
        "primary": provider == settings.MARKET_DATA_PRIMARY_PROVIDER,
    }
    feed = settings.MARKET_DATA_ALPACA_FEED if provider == "ALPACA" else Feed.TWELVE_DATA.value
    recent = (
        SourceStatus.objects.filter(provider=provider, market="US", feed=feed).first()
        if configured
        else None
    )
    checked_at = recent.checked_at if recent is not None else None
    error_code = recent.error_code if recent is not None else None
    sip_unverified = (
        provider == "ALPACA"
        and feed == Feed.SIP
        and (
            recent is None
            or not isinstance(recent.capabilities, dict)
            or recent.capabilities.get("latest_quote_entitlement_verified") is not True
            or checked_at is None
            or datetime.now(timezone.utc) - checked_at > timedelta(minutes=15)
        )
    )
    result.update(
        status=(
            SourceStatus.Status.NOT_CONFIGURED
            if not configured
            else recent.status
            if checked_at and recent is not None and recent.status in SourceStatus.Status.values
            else SourceStatus.Status.UNKNOWN
        ),
        market="US",
        feed=feed,
        instrument_types=(
            []
            if not configured or sip_unverified
            else [InstrumentType.STOCK, InstrumentType.ETF]
            if provider == "TWELVE_DATA"
            else list(InstrumentType)
        ),
        intervals=(
            []
            if not configured or sip_unverified
            else [Interval.DAY]
            if provider == "TWELVE_DATA"
            else list(Interval)
        ),
        adjustments=(
            [Adjustment.RAW, Adjustment.SPLIT, Adjustment.DIVIDEND, Adjustment.ALL]
            if configured and provider == "ALPACA" and not sip_unverified
            else [Adjustment.RAW]
            if configured and provider == "TWELVE_DATA"
            else []
        ),
        checked_at=_iso(checked_at),
        stale=checked_at is not None
        and datetime.now(timezone.utc) - checked_at > _SOURCE_STATUS_MAX_AGE,
        latency_ms=recent.latency_ms if recent is not None else None,
        quota_remaining=recent.quota_remaining if recent is not None else None,
        quota_reset_at=_iso(recent.quota_reset_at if recent is not None else None),
        freshness=(
            recent.freshness
            if recent is not None
            and recent.freshness in {"REALTIME", "DELAYED", "HISTORICAL", "UNKNOWN"}
            else None
        ),
        capability_status=(
            "NOT_CONFIGURED"
            if not configured
            else "LIMITED"
            if provider == "TWELVE_DATA" or sip_unverified
            else "CONFIGURED_UNVERIFIED"
            if recent is None
            or recent.status != SourceStatus.Status.UP
            or checked_at is None
            or datetime.now(timezone.utc) - checked_at > _SOURCE_STATUS_MAX_AGE
            else "PROBED"
        ),
        error_code=(
            error_code
            if error_code in _ERROR_CODES or error_code == "PROVIDER_NOT_CONFIGURED"
            else None
        ),
    )
    if provider == "TWELVE_DATA" and recent and recent.status == "UP" and not result["stale"]:
        if (
            isinstance(recent.capabilities, dict)
            and isinstance(recent.capabilities.get("provider_symbol"), str)
            and isinstance(recent.capabilities.get("provider_venue"), str)
        ):
            result.update(
                provider_symbol=recent.capabilities["provider_symbol"],
                provider_venue=recent.capabilities["provider_venue"],
                coverage_start=_safe_route_timestamp(recent.capabilities.get("coverage_start")),
                coverage_end=_safe_route_timestamp(recent.capabilities.get("coverage_end")),
            )
    return result


class SourceListView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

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
class SourceTestView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def post(self, request: Request, source_id: str) -> Response:
        provider = source_id.upper()
        if provider not in _PROVIDERS:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Unsupported market-data provider.",
                http_status=400,
            )
        if provider == "ALPACA" or settings.MARKET_DATA_PROVIDER_CONFIGURED[provider]:
            raw_key = request.headers.get("Idempotency-Key", "")
            try:
                key = UUID(raw_key)
            except ValueError:
                return problem(
                    kind="validation-error",
                    title="Validation error",
                    detail="Idempotency-Key must be a UUID.",
                    http_status=400,
                )
            if not isinstance(request.data, dict) or request.data:
                return problem(
                    kind="validation-error",
                    title="Validation error",
                    detail="The source test request must be an empty object.",
                    http_status=400,
                )
            try:
                accepted = accept_source_test(
                    provider=provider,
                    feed=settings.MARKET_DATA_ALPACA_FEED
                    if provider == "ALPACA"
                    else Feed.TWELVE_DATA.value,
                    configured=settings.MARKET_DATA_PROVIDER_CONFIGURED[provider],
                    idempotency_key=key,
                )
            except LookupError:
                return problem(
                    kind="provider-not-configured",
                    title="Provider not configured",
                    detail="The market-data source is not configured.",
                    http_status=503,
                )
            except ValueError as exc:
                if str(exc) != "idempotency-conflict":
                    raise
                return problem(
                    kind="idempotency-conflict",
                    title="Idempotency conflict",
                    detail="The Idempotency-Key was already used with a different request.",
                    http_status=409,
                )
            job = accepted.job
            status_url = f"/api/v1/system/jobs/{job.pk}"
            return Response(
                {
                    "job_id": str(job.pk),
                    "generation": job.generation,
                    "status": job.status,
                    "status_url": status_url,
                },
                status=status.HTTP_202_ACCEPTED,
                headers={"Location": status_url, "Cache-Control": "no-store"},
            )
        # Preserve the existing unconfigured Twelve Data response only; it is
        # not a successful provider probe.
        result = _source(provider)
        result["tested"] = False
        result["test_status"] = "NOT_CONFIGURED"
        response = Response(result)
        response["Cache-Control"] = "no-store"
        return response


# Only internal codes are public; provider messages and arbitrary JSON are not.
_QUALITY_CODES = frozenset(
    {"DELAYED", "STALE", "PARTIAL_RANGE", "MISSING_BARS", "SESSION_UNKNOWN", "OPEN_CANDLE"}
)
_ERROR_CODES = frozenset(ProviderErrorCode) | {
    "IMPORT_FAILED",
    "IMPORT_TIMEOUT",
    "FLOW_STEP_FAILED",
    "FLOW_STEP_TIMEOUT",
    "LEASE_EXPIRED",
    "RECOVERY_EXHAUSTED",
}


def _safe_codes(value: object, allowed: frozenset[str]) -> list[str]:
    if not isinstance(value, list):
        return []
    return sorted({code for code in value if isinstance(code, str) and code in allowed})


def _iso(value: datetime | None) -> str | None:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z") if value else None


def _safe_route_timestamp(value: object) -> str | None:
    if isinstance(value, str):
        try:
            return _iso(_parse_datetime(value))
        except (OverflowError, ValueError):
            pass
    return None


def _import_payload(run: ImportRun) -> dict[str, Any]:
    job = run.job
    route = run.selected_route if isinstance(run.selected_route, dict) else {}
    observations = run.request_observations if isinstance(run.request_observations, dict) else {}
    error_code = job.error_code if job.error_code in _ERROR_CODES else None
    if error_code is None and job.status in {Job.Status.FAILED, Job.Status.INTERRUPTED}:
        error_code = "IMPORT_FAILED"
    fallback = [
        {"provider": item["provider"], "error_code": item["error_code"]}
        for item in (run.fallback_decisions if isinstance(run.fallback_decisions, list) else [])
        if isinstance(item, dict)
        and item.get("provider") in ("ALPACA", "TWELVE_DATA")
        and isinstance(item.get("error_code"), str)
        and item["error_code"] in _ERROR_CODES
    ]
    return {
        "id": str(run.id),
        "job_id": str(run.job_id),
        "instrument_id": str(run.instrument_id),
        "status": job.status,
        "error_code": error_code,
        "interval": run.interval,
        "requested_from": _iso(run.requested_from),
        "requested_to": _iso(run.requested_to),
        "actual_from": _iso(run.actual_from),
        "actual_to": _iso(run.actual_to),
        "inserted_count": run.inserted_count,
        "updated_count": run.updated_count,
        "missing_count": run.missing_count,
        "selected_route": {
            "provider": run.provider,
            "provider_symbol": run.provider_symbol,
            "feed": run.feed,
            "adjustment": run.adjustment,
            "delayed": route["delayed"] if isinstance(route.get("delayed"), bool) else None,
            "stale": route["stale"] if isinstance(route.get("stale"), bool) else None,
            "fetched_at": _safe_route_timestamp(route.get("fetched_at")),
            "provider_venue": route.get("provider_venue") or run.instrument.exchange,
            "methodology": (
                route["methodology"]
                if route.get("methodology")
                in ("ALPACA_STOCK_BARS_V1", "TWELVE_RAW_DAILY_EXCHANGE_DATE_V1")
                else None
            ),
            "freshness": "NOT_FETCHED" if route.get("freshness") == "NOT_FETCHED" else "UNKNOWN",
            "currency": run.instrument.currency,
            "timezone": run.instrument.timezone,
            "session_coverage": (
                route["session_coverage"]
                if route.get("session_coverage") in ("verified", "unknown")
                else "unknown"
            ),
            "fallback_decisions": fallback,
        },
        "quality_flags": _safe_codes(observations.get("quality_flags"), _QUALITY_CODES),
        "issues": _safe_codes(run.issues, _QUALITY_CODES | _ERROR_CODES),
        "created_at": _iso(run.created_at),
        "started_at": _iso(run.started_at or job.started_at),
        "finished_at": _iso(job.finished_at),
    }


class ImportStatusView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()

    def get(self, request: Request, import_id: UUID) -> Response:
        del request
        run = ImportRun.objects.select_related("job", "instrument").filter(pk=import_id).first()
        if run is None:
            return problem(
                kind="import-not-found",
                title="Import not found",
                detail="The requested import does not exist.",
                http_status=status.HTTP_404_NOT_FOUND,
            )
        return Response(_import_payload(run), headers={"Cache-Control": "no-store"})


class CandleListView(ContractAPIView):
    authentication_classes: tuple[()] = ()
    permission_classes: tuple[()] = ()
    max_limit = 500

    def get(self, request: Request, instrument_id: UUID) -> Response:
        if not Instrument.objects.filter(pk=instrument_id).exists():
            return problem(
                kind="instrument-not-found",
                title="Instrument not found",
                detail="The requested instrument does not exist.",
                http_status=status.HTTP_404_NOT_FOUND,
            )

        params = request.query_params
        interval = params.get("interval")
        feed = params.get("feed")
        adjustment = params.get("adjustment")
        if not interval:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The interval query parameter is required.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )
        if (
            interval not in {value.value for value in Interval}
            or (feed is not None and feed not in {value.value for value in Feed})
            or (adjustment is not None and adjustment not in {value.value for value in Adjustment})
        ):
            return problem(
                kind="unsupported-capability",
                title="Unsupported capability",
                detail="The requested interval, feed or adjustment is unsupported.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            limit = int(params.get("limit", "500"))
            if not 1 <= limit <= self.max_limit:
                raise ValueError
            raw_start, raw_end = params.get("from"), params.get("to")
            if raw_start is None and raw_end is None:
                end = datetime.now(timezone.utc)
                start = end - MAX_RANGE
            elif raw_start is not None and raw_end is not None:
                start, end = _parse_datetime(raw_start), _parse_datetime(raw_end)
            else:
                raise ValueError
            if start >= end or end - start > MAX_RANGE:
                raise ValueError
            cursor = params.get("cursor")
            after = _parse_cursor(cursor) if cursor is not None else None
        except (OverflowError, ValueError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Candle range, limit or cursor is invalid.",
                http_status=status.HTTP_400_BAD_REQUEST,
            )

        candles = Candle.objects.filter(
            instrument_id=instrument_id, interval=interval, open_time__gte=start, open_time__lt=end
        )
        if feed is not None:
            candles = candles.filter(feed=feed)
        if adjustment is not None:
            candles = candles.filter(adjustment=adjustment)
        if after is not None:
            after_time, after_id = after
            candles = candles.filter(
                Q(open_time__lt=after_time) | Q(open_time=after_time, pk__lt=after_id)
            )
        # Select the newest page, then restore chronological order for charts.
        newest_rows = list(candles.order_by("-open_time", "-pk")[: limit + 1])
        has_more = len(newest_rows) > limit
        rows = list(reversed(newest_rows[:limit]))
        next_cursor = (
            f"{_iso(rows[0].open_time)}/{rows[0].pk}" if has_more else None
        )
        return Response(
            {
                "instrument": str(instrument_id),
                "interval": interval,
                "candles": [_candle_payload(candle) for candle in rows[:limit]],
                "next_cursor": next_cursor,
                "has_more": has_more,
                "truncated": has_more,
                "coverage": {
                    "from": _iso(rows[0].open_time) if rows else None,
                    "to": _iso(rows[-1].close_time) if rows else None,
                },
                "provenance": (
                    {
                        "provider": rows[-1].provider,
                        "feed": rows[-1].feed,
                        "adjustment": rows[-1].adjustment,
                        "currency": rows[-1].currency,
                        "delayed": any(row.delayed for row in rows),
                        "stale": any(row.stale for row in rows),
                    }
                    if rows
                    else None
                ),
            },
            headers={"Cache-Control": "no-store"},
        )


def _candle_payload(candle: Candle) -> dict[str, Any]:
    return {
        "id": candle.pk,
        "instrument_id": str(candle.instrument_id),
        "interval": candle.interval,
        "open_time": _iso(candle.open_time),
        "close_time": _iso(candle.close_time),
        "open": format(candle.open, "f"),
        "high": format(candle.high, "f"),
        "low": format(candle.low, "f"),
        "close": format(candle.close, "f"),
        "volume": format(candle.volume, "f") if candle.volume is not None else None,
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
        "quality_flags": _safe_codes(candle.quality_flags, _QUALITY_CODES),
    }


def _parse_datetime(value: str) -> datetime:
    if len(value) > 40 or "T" not in value:
        raise ValueError
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError
    return parsed.astimezone(timezone.utc)


def _parse_cursor(value: str) -> tuple[datetime, int]:
    if len(value) > 61:
        raise ValueError
    timestamp, candle_id = value.split("/", maxsplit=1)
    if not candle_id.isascii() or not candle_id.isdecimal():
        raise ValueError
    position = int(candle_id)
    if not 1 <= position <= 2**63 - 1:
        raise ValueError
    return _parse_datetime(timestamp), position
