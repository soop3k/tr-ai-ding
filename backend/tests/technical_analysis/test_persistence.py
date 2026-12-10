from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError

from jobs.maintenance import cleanup_terminal_jobs
from jobs.models import Job
from market_data.models import Instrument
from technical_analysis.indicators import Candle, calculate
from technical_analysis.models import AnalysisRun, AnalysisSnapshot, TechnicalAnalysisResult
from technical_analysis.persistence import (
    IdempotencyConflict,
    create_analysis_run,
    create_input_snapshot,
    persist_indicator_result,
)


pytestmark = [pytest.mark.django_db, pytest.mark.unit]


def _instrument() -> Instrument:
    return Instrument.objects.create(
        ticker="AAPL",
        exchange="XNAS",
        currency="USD",
        instrument_type=Instrument.InstrumentType.STOCK,
        name="Apple Inc.",
    )


def _candles() -> tuple[Candle, ...]:
    return tuple(
        Candle(
            open_time=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(days=index),
            high=Decimal(102 + index),
            low=Decimal(98 + index),
            close=Decimal(100 + index),
            volume=Decimal(1000 + index),
        )
        for index in range(3)
    )


def _snapshot(instrument: Instrument, **overrides) -> AnalysisSnapshot:
    values = {
        "instrument": instrument,
        "interval": "1D",
        "requested_from": datetime(2025, 12, 1, tzinfo=timezone.utc),
        "requested_to": datetime(2026, 1, 4, tzinfo=timezone.utc),
        "candles": _candles(),
        "provenance": {
            "provider": "ALPACA",
            "provider_symbol": "AAPL",
            "feed": "iex",
            "adjustment": "raw",
            "adapter_version": "2.1.0",
        },
        "selected_indicators": {"sma": {"period": 2}},
        "algorithm_versions": {"sma": "1.0.0"},
        "config_version": "technical-config-1",
    }
    values.update(overrides)
    return create_input_snapshot(**values)


def test_snapshot_freezes_normalized_inputs_provenance_and_versioned_configuration():
    instrument = _instrument()
    first = _snapshot(instrument)
    duplicate_content = _snapshot(instrument)

    assert first.content_hash == duplicate_content.content_hash
    assert first.content_hash_algorithm == "sha256"
    assert first.candles[0]["close"] == "100"
    assert first.provenance["feed"] == "iex"
    assert first.selected_indicators == {"sma": {"period": 2}}
    assert first.algorithm_versions == {"sma": "1.0.0"}
    assert first.config_version == "technical-config-1"
    assert AnalysisSnapshot.objects.count() == 2  # snapshots identify runs, not deduped content


def test_snapshot_identity_changes_when_input_provenance_or_configuration_changes():
    instrument = _instrument()
    original = _snapshot(instrument)
    changed = _snapshot(instrument, provenance={"provider": "ALPACA", "feed": "sip"})

    assert original.content_hash != changed.content_hash


def test_job_cleanup_skips_analysis_links_without_starving_eligible_jobs():
    now = datetime(2026, 3, 1, tzinfo=timezone.utc)

    def completed_job(job_type: str, days_old: int) -> Job:
        return Job.objects.create(
            job_type=job_type,
            status=Job.Status.COMPLETED,
            finished_at=now - timedelta(days=days_old),
            active_message_id=uuid4(),
            request_idempotency_key=uuid4(),
            request_hash=uuid4().hex,
        )

    protected = completed_job("TECHNICAL_ANALYSIS", 32)
    eligible = completed_job("SYSTEM_DIAGNOSTIC", 31)
    instrument = _instrument()
    snapshot = _snapshot(instrument)
    run = create_analysis_run(instrument=instrument, snapshot=snapshot, job=protected)
    result = persist_indicator_result(run=run, result=calculate("sma", _candles(), {"period": 2}))

    # The older protected job must not consume this one-record batch.
    assert cleanup_terminal_jobs(now=now, batch_size=1) == 1
    assert not Job.objects.filter(pk=eligible.pk).exists()
    assert Job.objects.filter(pk=protected.pk).exists()
    assert AnalysisRun.objects.filter(pk=run.pk, job=protected, input_snapshot=snapshot).exists()
    assert AnalysisSnapshot.objects.filter(
        pk=snapshot.pk,
        content_hash=snapshot.content_hash,
    ).exists()
    assert TechnicalAnalysisResult.objects.filter(pk=result.pk, snapshot=snapshot).exists()


def test_snapshot_identity_includes_canonical_instrument_identity():
    original_instrument = _instrument()
    second_instrument = Instrument.objects.create(
        ticker="MSFT",
        exchange="XNAS",
        currency="USD",
        instrument_type=Instrument.InstrumentType.STOCK,
        name="Microsoft Corporation",
    )
    original = _snapshot(original_instrument)
    second = _snapshot(second_instrument)

    assert original.content_hash != second.content_hash


def test_snapshot_identity_includes_requested_range_and_instrument_timezone():
    instrument = _instrument()
    original = _snapshot(instrument)
    changed_range = _snapshot(
        instrument,
        requested_from=datetime(2025, 11, 1, tzinfo=timezone.utc),
    )
    instrument.timezone = "America/New_York"
    instrument.save()
    changed_timezone = _snapshot(instrument)

    assert original.requested_from == datetime(2025, 12, 1, tzinfo=timezone.utc)
    assert original.requested_to == datetime(2026, 1, 4, tzinfo=timezone.utc)
    assert original.instrument_timezone == "UTC"
    assert original.content_hash != changed_range.content_hash
    assert original.content_hash != changed_timezone.content_hash


@pytest.mark.parametrize(
    "non_finite",
    [
        float("nan"),
        float("inf"),
        float("-inf"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_snapshot_rejects_non_finite_provenance_values(non_finite):
    instrument = _instrument()

    with pytest.raises(ValueError, match="finite"):
        _snapshot(instrument, provenance={"invalid_numeric": non_finite})

    assert AnalysisSnapshot.objects.count() == 0


def test_snapshot_and_result_rows_reject_in_place_mutation():
    snapshot = _snapshot(_instrument())
    snapshot.provenance = {"provider": "CHANGED"}

    with pytest.raises(ValidationError, match="immutable"):
        snapshot.save()


def test_append_only_rows_reject_queryset_updates_and_deletes():
    instrument = _instrument()
    snapshot = _snapshot(instrument)
    run = create_analysis_run(instrument=instrument, snapshot=snapshot)
    result = persist_indicator_result(run=run, result=calculate("sma", _candles(), {"period": 2}))

    with pytest.raises(ValidationError, match="immutable"):
        AnalysisSnapshot.objects.filter(pk=snapshot.pk).update(provenance={"changed": True})
    with pytest.raises(ValidationError, match="immutable"):
        AnalysisSnapshot.objects.filter(pk=snapshot.pk).delete()
    with pytest.raises(ValidationError, match="immutable"):
        TechnicalAnalysisResult.objects.filter(pk=result.pk).update(status="FAILED")
    with pytest.raises(ValidationError, match="immutable"):
        TechnicalAnalysisResult.objects.filter(pk=result.pk).delete()

    snapshot.refresh_from_db()
    result.refresh_from_db()
    assert snapshot.provenance["provider"] == "ALPACA"
    assert result.status == "available"


def test_result_persistence_is_idempotent_for_the_same_logical_effect():
    instrument = _instrument()
    snapshot = _snapshot(instrument)
    run = create_analysis_run(instrument=instrument, snapshot=snapshot)
    result = calculate("sma", _candles(), {"period": 2})

    first = persist_indicator_result(run=run, result=result, effect_key="sma:period=2")
    retry = persist_indicator_result(run=run, result=result, effect_key="sma:period=2")

    assert retry.pk == first.pk
    assert TechnicalAnalysisResult.objects.count() == 1
    assert first.values[0]["value"] == "100.5"
    assert first.algorithm_version == "1.0.0"
    assert first.parameters == {"period": 2}
    assert first.snapshot_id == snapshot.pk


def test_reusing_effect_key_for_a_different_output_is_rejected_without_overwrite():
    instrument = _instrument()
    snapshot = _snapshot(instrument)
    run = create_analysis_run(instrument=instrument, snapshot=snapshot)
    original = calculate("sma", _candles(), {"period": 2})
    changed = calculate("sma", _candles(), {"period": 3})
    persisted = persist_indicator_result(run=run, result=original, effect_key="technical-step")

    with pytest.raises(IdempotencyConflict):
        persist_indicator_result(run=run, result=changed, effect_key="technical-step")

    persisted.refresh_from_db()
    assert persisted.parameters == {"period": 2}
    assert TechnicalAnalysisResult.objects.count() == 1


def test_snapshot_rejects_unordered_or_out_of_range_candles():
    instrument = _instrument()
    candles = _candles()
    with pytest.raises(ValueError, match="strictly ordered"):
        _snapshot(instrument, candles=(candles[1], candles[0]))
    with pytest.raises(ValueError, match="requested range"):
        _snapshot(
            instrument,
            candles=(candles[0],),
            requested_to=datetime(2025, 12, 31, tzinfo=timezone.utc),
        )

    assert AnalysisSnapshot.objects.count() == 0


def test_result_effect_key_defaults_to_stable_indicator_and_parameters():
    instrument = _instrument()
    run = create_analysis_run(instrument=instrument, snapshot=_snapshot(instrument))
    result = calculate("sma", _candles(), {"period": 2})

    one = persist_indicator_result(run=run, result=result)
    again = persist_indicator_result(run=run, result=result)

    assert one.effect_key == "sma:1.0.0:period=2"
    assert one.pk == again.pk


def test_run_requires_its_snapshot_to_belong_to_same_instrument():
    one = _instrument()
    other = Instrument.objects.create(
        ticker="MSFT",
        exchange="XNAS",
        currency="USD",
        instrument_type=Instrument.InstrumentType.STOCK,
        name="Microsoft",
    )
    snapshot = _snapshot(one)

    with pytest.raises(ValidationError, match="same instrument"):
        create_analysis_run(instrument=other, snapshot=snapshot)


def test_persisted_business_records_cannot_be_deleted():
    instrument = _instrument()
    snapshot = _snapshot(instrument)
    run = create_analysis_run(instrument=instrument, snapshot=snapshot)
    result = persist_indicator_result(run=run, result=calculate("sma", _candles(), {"period": 2}))

    with pytest.raises(ValidationError, match="immutable"):
        snapshot.delete()
    with pytest.raises(ValidationError, match="immutable"):
        result.delete()


def test_analysis_run_is_a_stable_reference_to_the_immutable_snapshot():
    instrument = _instrument()
    snapshot = _snapshot(instrument)
    run = create_analysis_run(instrument=instrument, snapshot=snapshot)

    assert isinstance(run, AnalysisRun)
    assert run.input_snapshot_id == snapshot.pk
    assert run.instrument_id == instrument.pk
