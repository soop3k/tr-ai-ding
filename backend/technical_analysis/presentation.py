"""HTTP contracts for manual deterministic technical analysis."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any, cast
from uuid import UUID

from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response

from jobs.application import accept_technical_analysis
from jobs.presentation import ContractAPIView, _validation_errors, problem

from .application import configuration, run_payload, snapshot_payload
from .indicators import registry

_PAIRED_CONFIG_KEYS = {
    "main_interval",
    "main_history_days",
    "confirmation_interval",
    "confirmation_history_days",
    "layers",
}
_PAIRED_INTERVALS = {"5m", "15m", "1h", "1D"}
_PAIRED_LAYERS = set(registry) | {
    "ema20",
    "ema50",
    "sma20",
    "sma50",
    "support_resistance",
    "volume",
    "rvol",
}


def _validate_paired_configuration(value: object) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) - _PAIRED_CONFIG_KEYS:
        raise serializers.ValidationError("Unsupported paired configuration field.")
    for key in ("main_interval", "confirmation_interval"):
        if key in value and value[key] not in _PAIRED_INTERVALS:
            raise serializers.ValidationError(f"{key} is unsupported.")
    for key in ("main_history_days", "confirmation_history_days"):
        if key in value and (type(value[key]) is not int or not 1 <= value[key] <= 1827):
            raise serializers.ValidationError(f"{key} must be between 1 and 1827.")
    layers = value.get("layers")
    if layers is not None:
        if not isinstance(layers, dict) or set(layers) - {"main", "confirmation"}:
            raise serializers.ValidationError("layers must contain main and confirmation only.")
        for series in ("main", "confirmation"):
            values = layers.get(series)
            if not isinstance(values, list) or not all(item in _PAIRED_LAYERS for item in values):
                raise serializers.ValidationError("layers contains an unsupported indicator.")
    return value


class JsonIntegerField(serializers.IntegerField):
    def to_internal_value(self, data: Any) -> int:
        if isinstance(data, bool) or not isinstance(data, (int, float)):
            self.fail("invalid")
        return super().to_internal_value(data)


class OffsetDateTimeField(serializers.DateTimeField):
    def enforce_timezone(self, value: datetime) -> datetime:
        if timezone.is_naive(value):
            raise serializers.ValidationError(
                "Timestamp must include a UTC offset.",
                code="timezone_required",
            )
        return super().enforce_timezone(value)


class TechnicalRunSerializer(serializers.Serializer[dict[str, Any]]):
    instrument_id = serializers.UUIDField()
    interval = serializers.ChoiceField(choices=("5m", "15m", "1h", "1D"))
    history_days = JsonIntegerField(min_value=1, max_value=366, required=False)
    from_date = OffsetDateTimeField(required=False, source="from")
    to_date = OffsetDateTimeField(required=False, source="to")
    indicators = serializers.DictField(
        child=serializers.DictField(child=JsonIntegerField()),
        required=False,
    )
    configuration = serializers.DictField(required=False)

    def to_internal_value(self, data: Any) -> dict[str, Any]:
        if isinstance(data, Mapping) and set(data) - set(self.fields):
            raise serializers.ValidationError(
                {"non_field_errors": ["Unrecognized technical-run fields."]},
            )
        # DRF's base serializer stub erases this serializer's validated-data type.
        return cast(dict[str, Any], super().to_internal_value(data))

    def validate_indicators(self, value: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
        if not value or len(value) > len(registry):
            raise serializers.ValidationError("Select one or more configured indicators.")
        for key, parameters in value.items():
            spec = registry.get(key)
            if spec is None:
                raise serializers.ValidationError(f"Unsupported indicator: {key}.")
            if set(parameters) - set(spec.defaults):
                raise serializers.ValidationError(f"Unsupported parameter for {key}.")
            effective = {**spec.defaults, **parameters}
            for name, parameter_value in effective.items():
                minimum, maximum = spec.parameter_bounds[name]
                if isinstance(parameter_value, bool) or not minimum <= parameter_value <= maximum:
                    raise serializers.ValidationError(
                        f"{key}.{name} must be between {minimum} and {maximum}."
                    )
            if key == "macd" and effective["fast_period"] >= effective["slow_period"]:
                raise serializers.ValidationError("macd.fast_period must be less than slow_period.")
        return {key: {**registry[key].defaults, **parameters} for key, parameters in value.items()}

    def validate_configuration(self, value: dict[str, Any]) -> dict[str, Any]:
        return _validate_paired_configuration(value)

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        start, end = attrs.get("from"), attrs.get("to")
        history_days_supplied = "history_days" in attrs
        if (start is None) != (end is None):
            raise serializers.ValidationError("from_date and to_date must be supplied together.")
        if start is None:
            end = timezone.now()
            history_days = attrs.get("history_days", 90)
            start = end - timedelta(days=history_days)
            attrs["history_days"] = history_days
        elif (
            start is not None
            and end is not None
            and (end <= start or end - start > timedelta(days=366) or end > timezone.now())
        ):
            raise serializers.ValidationError(
                "The range must be increasing, at most 366 days, and not in the future."
            )
        elif history_days_supplied:
            raise serializers.ValidationError("Use either history_days or from_date/to_date.")
        attrs["from"], attrs["to"] = start, end
        attrs.setdefault("indicators", {key: dict(spec.defaults) for key, spec in registry.items()})
        return attrs


class AnalysisConfigurationView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request) -> Response:
        del request
        response = Response(configuration())
        response["Cache-Control"] = "no-store"
        return response


@method_decorator(csrf_protect, name="dispatch")
class TechnicalRunCreateView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def post(self, request: Request) -> Response:
        raw_key = request.headers.get("Idempotency-Key", "")
        try:
            key = UUID(raw_key)
        except (ValueError, AttributeError):
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="Idempotency-Key must be a UUID.",
                http_status=400,
            )
        serializer = TechnicalRunSerializer(data=request.data)
        if not serializer.is_valid():
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="The technical-run request is invalid.",
                http_status=400,
                errors=_validation_errors(serializer.errors),
            )
        payload = dict(serializer.validated_data)
        payload["instrument_id"] = str(payload["instrument_id"])
        payload["from"] = payload["from"].isoformat()
        payload["to"] = payload["to"].isoformat()
        try:
            accepted = accept_technical_analysis(payload=payload, idempotency_key=key)
        except LookupError:
            return problem(
                kind="instrument-not-found",
                title="Instrument not found",
                detail="The requested instrument does not exist.",
                http_status=404,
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
        url = f"/api/v1/system/jobs/{job.pk}"
        response = Response(
            {
                "job_id": str(job.pk),
                "generation": job.generation,
                "status": job.status,
                "status_url": url,
            },
            status=status.HTTP_202_ACCEPTED,
        )
        response["Location"] = url
        response["Cache-Control"] = "no-store"
        return response


class AnalysisRunView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, run_id: UUID) -> Response:
        del request
        payload = run_payload(run_id)
        return (
            Response(payload)
            if payload
            else problem(
                kind="not-found",
                title="Not found",
                detail="The analysis run was not found.",
                http_status=404,
            )
        )


class AnalysisSnapshotView(ContractAPIView):
    authentication_classes = ()
    permission_classes = ()

    def get(self, request: Request, run_id: UUID) -> Response:
        try:
            offset = int(request.query_params.get("offset", "0"))
            limit = int(request.query_params.get("limit", "100"))
        except ValueError:
            offset, limit = -1, -1
        if offset < 0 or not 1 <= limit <= 500:
            return problem(
                kind="validation-error",
                title="Validation error",
                detail="offset must be non-negative and limit must be between 1 and 500.",
                http_status=400,
            )
        payload = snapshot_payload(run_id, offset=offset, limit=limit)
        return (
            Response(payload)
            if payload
            else problem(
                kind="not-found",
                title="Not found",
                detail="The analysis run was not found.",
                http_status=404,
            )
        )
