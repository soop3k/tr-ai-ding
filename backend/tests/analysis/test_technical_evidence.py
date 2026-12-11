from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from analysis.adapters import TechnicalReadAdapter
from market_data.models import Instrument
from technical_analysis.indicators import Candle, calculate
from technical_analysis.models import AnalysisRun
from technical_analysis.persistence import (
    create_analysis_run,
    create_input_snapshot,
    persist_indicator_result,
)

pytestmark = [pytest.mark.unit, pytest.mark.django_db]


def test_frozen_technical_reader_reuses_original_storage_without_recomputation():
    instrument = Instrument.objects.create(
        ticker="AAPL", exchange="XNAS", currency="USD", instrument_type="STOCK", name="Apple"
    )
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    candles = tuple(
        Candle(start + timedelta(days=index), Decimal(103), Decimal(99), Decimal(100 + index), None)
        for index in range(3)
    )
    snapshot = create_input_snapshot(
        instrument=instrument,
        interval="1D",
        requested_from=start,
        requested_to=start + timedelta(days=4),
        candles=candles,
        provenance={"closed_only": True, "routes": [{"feed": "iex"}]},
        selected_indicators={"sma": {"period": 2}},
        algorithm_versions={"sma": "1.0.0"},
        config_version="technical1",
    )
    run = create_analysis_run(instrument=instrument, snapshot=snapshot)
    persisted = persist_indicator_result(run=run, result=calculate("sma", candles, {"period": 2}))
    adapter = TechnicalReadAdapter()
    assert adapter.completed(run.id) is None  # unfinished results cannot seed AI
    run.status = AnalysisRun.Status.COMPLETED
    run.save(update_fields=("status",))
    frozen = adapter.completed(run.id)
    assert frozen is not None
    assert frozen.snapshot_id == snapshot.id
    assert frozen.snapshot_hash == snapshot.content_hash
    assert frozen.candles == tuple(snapshot.candles)
    assert frozen.provenance == snapshot.provenance
    assert frozen.indicators[0].values == tuple(persisted.values)
