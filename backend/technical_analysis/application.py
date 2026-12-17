"""Application services for reproducible technical runs and bounded reads."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone as utc_timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from django.db import transaction
from django.utils import timezone

from jobs.models import Job, JobAttempt, JobStep
from market_data.analysis_port import AnalysisAcquisitionError, AnalysisWindow, fill_analysis_gaps
from market_data.models import Candle, Instrument
from market_data.provider_port import Interval
from technical_analysis.indicators import Candle as InputCandle, calculate, registry
from technical_analysis.models import AnalysisRun, AnalysisSnapshot, TechnicalAnalysisResult
from technical_analysis.persistence import (
    create_analysis_run,
    create_input_snapshot,
    persist_indicator_result,
)

CONFIG_VERSION = "1"
MAX_INPUT_CANDLES = 5000
MAX_RESULT_VALUES = 5000
TECHNICAL_INPUT_STEP = "technical_data_acquisition"
TECHNICAL_CALCULATION_STEP = "technical_calculation"


class TechnicalInputLimitExceeded(ValueError):
    """The requested range contains too many closed candles to analyze as a whole."""


def _ensure_compatible_series(rows: list[Candle]) -> None:
    series = {
        (row.provider, row.feed, row.adjustment, row.price_basis, row.currency) for row in rows
    }
    if len(series) > 1:
        raise ValueError("incompatible-candle-series")


def _bounded_result_values(values: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    return values[:MAX_RESULT_VALUES], len(values) > MAX_RESULT_VALUES


def configuration() -> dict[str, Any]:
    return {
        "config_version": CONFIG_VERSION,
        "max_input_candles": MAX_INPUT_CANDLES,
        "indicators": {
            key: {
                "algorithm_version": spec.algorithm_version,
                "defaults": dict(spec.defaults),
                "parameters": {
                    name: {"minimum": bounds[0], "maximum": bounds[1]}
                    for name, bounds in spec.parameter_bounds.items()
                },
                "unit": spec.unit,
            }
            for key, spec in registry.items()
        },
        "defaults": {"interval": "1D", "history_days": 90},
        "presets": {
            "INTRADAY": {
                "main_interval": "5m",
                "main_history_days": 30,
                "confirmation_interval": "1h",
                "confirmation_history_days": 60,
            },
            "SWING": {
                "main_interval": "1h",
                "main_history_days": 60,
                "confirmation_interval": "1D",
                "confirmation_history_days": 365,
            },
        },
    }


def execute_technical_analysis(
    job_id: UUID, *, execution_id: UUID, generation: int
) -> dict[str, Any]:
    """Freeze closed market inputs, calculate in Python, and persist idempotent outputs."""
    job = Job.objects.get(pk=job_id, job_type="TECHNICAL_ANALYSIS")
    request = job.payload
    instrument = Instrument.objects.get(pk=request["instrument_id"])
    start = datetime.fromisoformat(request["from"])
    end = datetime.fromisoformat(request["to"])
    if start.tzinfo is None or end.tzinfo is None:
        raise ValueError("analysis range timestamps must include timezone")
    now = timezone.now()
    if start >= now or end > now:
        raise ValueError("analysis range cannot include future time")
    selected = request["indicators"]
    versions = {key: registry[key].algorithm_version for key in selected}
    run = AnalysisRun.objects.filter(job=job).select_related("input_snapshot").first()
    acquisition: dict[str, object] = {"reused_snapshot": True}
    if run is None:

        def fence() -> None:
            locked = Job.objects.select_for_update().get(pk=job_id)
            _require_owner(locked, execution_id, generation)

        with transaction.atomic():
            fence()
        try:
            acquired = fill_analysis_gaps(
                AnalysisWindow(
                    instrument.pk,
                    Interval(request["interval"]),
                    start.astimezone(utc_timezone.utc),
                    end.astimezone(utc_timezone.utc),
                    MAX_INPUT_CANDLES,
                ),
                fence=fence,
                fetch_uncovered_edges=True,
            )
        except AnalysisAcquisitionError as error:
            if error.code == "ANALYSIS_INPUT_LIMIT_EXCEEDED":
                raise TechnicalInputLimitExceeded from error
            raise
        acquisition = asdict(acquired)
        market_rows = list(
            Candle.objects.filter(
                instrument=instrument,
                interval=request["interval"],
                is_closed=True,
                open_time__gte=start,
                close_time__lte=end,
            ).order_by("open_time")[: MAX_INPUT_CANDLES + 1]
        )
        if len(market_rows) > MAX_INPUT_CANDLES:
            raise TechnicalInputLimitExceeded
        _ensure_compatible_series(market_rows)
        candles = tuple(
            InputCandle(
                open_time=row.open_time,
                high=row.high,
                low=row.low,
                close=row.close,
                volume=row.volume,
            )
            for row in market_rows
        )
        provenance = {
            "routes": [
                {
                    "open_time": row.open_time,
                    "close_time": row.close_time,
                    "provider": row.provider,
                    "provider_symbol": row.provider_symbol,
                    "feed": row.feed,
                    "adjustment": row.adjustment,
                    "price_basis": row.price_basis,
                    "currency": row.currency,
                    "delayed": row.delayed,
                    "stale": row.stale,
                    "fetched_at": row.fetched_at,
                    "adapter_version": row.adapter_version,
                }
                for row in market_rows
            ],
            "closed_only": True,
            "acquisition": acquisition,
        }
        with transaction.atomic():
            locked_job = Job.objects.select_for_update().get(pk=job_id)
            _require_owner(locked_job, execution_id, generation)
            snapshot = create_input_snapshot(
                instrument=instrument,
                interval=request["interval"],
                requested_from=start,
                requested_to=end,
                candles=candles,
                provenance=provenance,
                selected_indicators=selected,
                algorithm_versions=versions,
                config_version=CONFIG_VERSION,
            )
            run = create_analysis_run(
                instrument=instrument,
                snapshot=snapshot,
                effective_config={
                    "interval": request["interval"],
                    "from": start,
                    "to": end,
                    "indicators": selected,
                    "config_version": CONFIG_VERSION,
                    "configuration": request.get("configuration"),
                },
                job=job,
            )
    else:
        snapshot = run.input_snapshot
        candles = tuple(
            InputCandle(
                open_time=datetime.fromisoformat(item["open_time"].replace("Z", "+00:00")),
                high=Decimal(item["high"]),
                low=Decimal(item["low"]),
                close=Decimal(item["close"]),
                volume=Decimal(item["volume"]) if item["volume"] is not None else None,
            )
            for item in snapshot.candles
        )
    with transaction.atomic():
        locked_job = Job.objects.select_for_update().get(pk=job_id)
        _require_owner(locked_job, execution_id, generation)
        _begin_technical_calculation(locked_job, execution_id, acquisition)
        run.status = AnalysisRun.Status.RUNNING
        run.save(update_fields=("status",))
    calculated = [calculate(key, candles, parameters) for key, parameters in selected.items()]
    insufficient = not candles or any(result.status != "available" for result in calculated)
    with transaction.atomic():
        locked_job = Job.objects.select_for_update().get(pk=job_id)
        _require_owner(locked_job, execution_id, generation)
        for result in calculated:
            persist_indicator_result(
                run=run,
                result=result,
                evidence_refs=[
                    {"snapshot_id": str(snapshot.pk), "content_hash": snapshot.content_hash}
                ],
            )
        run.status = "INSUFFICIENT_DATA" if insufficient else AnalysisRun.Status.COMPLETED
        run.finished_at = timezone.now()
        run.save(update_fields=("status", "finished_at"))
    return {
        "outcome": "INSUFFICIENT_DATA" if insufficient else "COMPLETED",
        "analysis_run_id": str(run.pk),
        "snapshot_id": str(snapshot.pk),
        "result_url": f"/api/v1/analysis/runs/{run.pk}",
        "snapshot_url": f"/api/v1/analysis/runs/{run.pk}/snapshot",
    }


def _begin_technical_calculation(
    job: Job, execution_id: UUID, acquisition: dict[str, object]
) -> None:
    now = timezone.now()
    JobStep.objects.filter(
        execution_id=execution_id,
        step_id=TECHNICAL_INPUT_STEP,
        status=JobStep.Status.RUNNING,
    ).update(status=JobStep.Status.COMPLETED, finished_at=now, heartbeat_at=now, result=acquisition)
    trace_id = JobAttempt.objects.values_list("trace_id", flat=True).get(pk=execution_id)
    JobStep.objects.get_or_create(
        execution_id=execution_id,
        step_id=TECHNICAL_CALCULATION_STEP,
        defaults={
            "job": job,
            "attempt_number": job.attempt_count,
            "heartbeat_at": now,
            "trace_id": trace_id,
        },
    )
    job.current_step = TECHNICAL_CALCULATION_STEP
    job.progress = 50
    job.save(update_fields=("current_step", "progress", "updated_at"))


def _require_owner(job: Job, execution_id: UUID, generation: int) -> None:
    if (
        job.status != Job.Status.RUNNING
        or job.active_execution_id != execution_id
        or job.generation != generation
        or job.lease_until is None
        or job.lease_until <= timezone.now()
    ):
        raise RuntimeError("technical-analysis execution lost its job fence")


def run_payload(run_id: UUID) -> dict[str, Any] | None:
    run = (
        AnalysisRun.objects.select_related("input_snapshot", "job", "instrument")
        .filter(pk=run_id)
        .first()
    )
    if run is None:
        return None
    results = list(
        TechnicalAnalysisResult.objects.filter(analysis_run=run).order_by("indicator_key")
    )
    result_payload = []
    for item in results:
        values, truncated = _bounded_result_values(item.values)
        result_payload.append(
            {
                "indicator": item.indicator_key,
                "algorithm_version": item.algorithm_version,
                "parameters": item.parameters,
                "status": item.status,
                "unit": item.unit,
                "values": values,
                "values_truncated": truncated,
                "evidence_refs": item.evidence_refs,
            }
        )
    return {
        "id": str(run.pk),
        "job_id": str(run.job_id),
        "instrument": {
            "ticker": run.instrument.ticker,
            "name": run.instrument.name,
            "exchange": run.instrument.exchange,
            "currency": run.instrument.currency,
        },
        "status": run.status,
        "snapshot_id": str(run.input_snapshot_id),
        "effective_config": run.effective_config,
        "created_at": run.created_at.isoformat(),
        "finished_at": run.finished_at.isoformat() if run.finished_at else None,
        "results": result_payload,
    }


def snapshot_payload(run_id: UUID, *, offset: int = 0, limit: int = 100) -> dict[str, Any] | None:
    run = AnalysisRun.objects.select_related("input_snapshot").filter(pk=run_id).first()
    if run is None:
        return None
    snapshot: AnalysisSnapshot = run.input_snapshot
    page = slice(offset, offset + limit)
    provenance = dict(snapshot.provenance)
    routes = provenance.get("routes")
    if isinstance(routes, list):
        provenance["routes"] = routes[page]
    return {
        "id": str(snapshot.pk),
        "content_hash": snapshot.content_hash,
        "instrument_id": str(snapshot.instrument_id),
        "interval": snapshot.interval,
        "instrument_timezone": snapshot.instrument_timezone,
        "requested_from": snapshot.requested_from.isoformat(),
        "requested_to": snapshot.requested_to.isoformat(),
        "start_time": snapshot.start_time.isoformat() if snapshot.start_time else None,
        "end_time": snapshot.end_time.isoformat() if snapshot.end_time else None,
        "candles": snapshot.candles[page],
        "offset": offset,
        "limit": limit,
        "total": len(snapshot.candles),
        "provenance": provenance,
        "indicators": snapshot.selected_indicators,
        "algorithm_versions": snapshot.algorithm_versions,
        "config_version": snapshot.config_version,
    }
