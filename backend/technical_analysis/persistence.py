"""Transactional persistence helpers for immutable analysis snapshots and effects."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Mapping, Sequence

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from jobs.models import Job
from market_data.models import Instrument
from technical_analysis.indicators import Candle, IndicatorResult
from technical_analysis.models import AnalysisRun, AnalysisSnapshot, TechnicalAnalysisResult


class IdempotencyConflict(ValueError):
    """A logical persistence effect key was reused for different content."""


def _decimal_text(value: Decimal) -> str:
    if not value.is_finite():
        raise ValueError("snapshot numeric values must be finite")
    if value == 0:
        return "0"
    return format(value.normalize(), "f")


def _json_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        return _decimal_text(value)
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError("snapshot numeric values must be finite")
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("snapshot timestamps must be timezone-aware")
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, Mapping):
        return {str(key): _json_value(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    raise TypeError(f"unsupported snapshot JSON value: {type(value).__name__}")


def _canonical_json(value: Any) -> str:
    return json.dumps(_json_value(value), sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _digest(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _serialize_candle(candle: Candle) -> dict[str, Any]:
    if candle.open_time.tzinfo is None or candle.open_time.utcoffset() is None:
        raise ValueError("snapshot candle timestamps must be timezone-aware")
    return {
        "open_time": _json_value(candle.open_time),
        "high": _json_value(candle.high),
        "low": _json_value(candle.low),
        "close": _json_value(candle.close),
        "volume": _json_value(candle.volume),
    }


def create_input_snapshot(
    *,
    instrument: Instrument,
    interval: str,
    requested_from: datetime,
    requested_to: datetime,
    candles: Sequence[Candle],
    provenance: Mapping[str, Any],
    selected_indicators: Mapping[str, Mapping[str, int]],
    algorithm_versions: Mapping[str, str],
    config_version: str,
) -> AnalysisSnapshot:
    """Persist a run-specific input snapshot with a deterministic content hash."""
    for boundary in (requested_from, requested_to):
        if boundary.tzinfo is None or boundary.utcoffset() is None:
            raise ValueError("requested input range timestamps must be timezone-aware")
    if requested_from > requested_to:
        raise ValueError("requested input range must be ordered")
    ordered = tuple(candles)
    if any(left.open_time >= right.open_time for left, right in zip(ordered, ordered[1:])):
        raise ValueError("snapshot candles must be strictly ordered by open_time")
    if any(
        candle.open_time < requested_from or candle.open_time > requested_to for candle in ordered
    ):
        raise ValueError("snapshot candles must fall within the requested range")
    normalized_candles = [_serialize_candle(candle) for candle in ordered]
    normalized_provenance = _json_value(provenance)
    normalized_indicators = _json_value(selected_indicators)
    normalized_versions = _json_value(algorithm_versions)
    identity = {
        "instrument": {
            "id": str(instrument.pk),
            "ticker": instrument.ticker,
            "exchange": instrument.exchange,
            "currency": instrument.currency,
            "instrument_type": instrument.instrument_type,
            "timezone": instrument.timezone,
        },
        "interval": interval,
        "requested_from": _json_value(requested_from),
        "requested_to": _json_value(requested_to),
        "candles": normalized_candles,
        "provenance": normalized_provenance,
        "selected_indicators": normalized_indicators,
        "algorithm_versions": normalized_versions,
        "config_version": config_version,
        "schema_version": "1",
        "content_hash_algorithm": "sha256",
    }
    return AnalysisSnapshot.objects.create(
        instrument=instrument,
        interval=interval,
        instrument_timezone=instrument.timezone,
        requested_from=requested_from,
        requested_to=requested_to,
        start_time=ordered[0].open_time if ordered else None,
        end_time=ordered[-1].open_time if ordered else None,
        candles=normalized_candles,
        provenance=normalized_provenance,
        selected_indicators=normalized_indicators,
        algorithm_versions=normalized_versions,
        config_version=config_version,
        content_hash=_digest(identity),
    )


def create_analysis_run(
    *,
    instrument: Instrument,
    snapshot: AnalysisSnapshot,
    effective_config: Mapping[str, Any] | None = None,
    job: Job | None = None,
) -> AnalysisRun:
    if snapshot.instrument_id != instrument.pk:
        raise ValidationError("analysis run and snapshot must use the same instrument")
    if job is not None and job.pk is None:
        raise ValueError("job must be persisted before linking it to an analysis run")
    return AnalysisRun.objects.create(
        instrument=instrument,
        input_snapshot=snapshot,
        effective_config=_json_value(effective_config or {}),
        job=job,
    )


def _serialize_result(result: IndicatorResult) -> list[dict[str, Any]]:
    return [
        {
            "timestamp": _json_value(point.timestamp),
            "value": _json_value(point.value),
            "components": _json_value(point.components),
        }
        for point in result.values
    ]


def _default_effect_key(result: IndicatorResult) -> str:
    parameters = ",".join(f"{key}={value}" for key, value in sorted(result.parameters.items()))
    return f"{result.key}:{result.algorithm_version}:{parameters}"


@transaction.atomic
def persist_indicator_result(
    *,
    run: AnalysisRun,
    result: IndicatorResult,
    effect_key: str | None = None,
    evidence_refs: Sequence[Mapping[str, Any]] = (),
) -> TechnicalAnalysisResult:
    """Persist one immutable calculation effect; retries return the accepted row."""
    if run.pk is None:
        raise ValueError("analysis run must be persisted before saving a result")
    if run.input_snapshot_id is None:
        raise ValueError("analysis run requires an input snapshot")
    normalized_values = _serialize_result(result)
    normalized_evidence = _json_value(evidence_refs)
    logical_key = effect_key or _default_effect_key(result)
    if not logical_key or len(logical_key) > 255:
        raise ValueError("effect_key must contain 1 to 255 characters")
    payload = {
        "indicator_key": result.key,
        "algorithm_version": result.algorithm_version,
        "parameters": _json_value(result.parameters),
        "status": result.status,
        "unit": result.unit,
        "values": normalized_values,
        "evidence_refs": normalized_evidence,
        "snapshot_hash": run.input_snapshot.content_hash,
    }
    effect_hash = _digest(payload)
    defaults = {
        "snapshot_id": run.input_snapshot_id,
        "indicator_key": result.key,
        "algorithm_version": result.algorithm_version,
        "parameters": _json_value(result.parameters),
        "status": result.status,
        "unit": result.unit,
        "values": normalized_values,
        "evidence_refs": normalized_evidence,
        "effect_hash": effect_hash,
    }
    try:
        persisted, created = TechnicalAnalysisResult.objects.get_or_create(
            analysis_run=run, effect_key=logical_key, defaults=defaults
        )
    except IntegrityError:
        # A concurrent insert may win after get_or_create's initial lookup.
        persisted = TechnicalAnalysisResult.objects.get(analysis_run=run, effect_key=logical_key)
        created = False
    if not created and persisted.effect_hash != effect_hash:
        raise IdempotencyConflict(
            f"effect key {logical_key!r} already identifies different content"
        )
    return persisted
