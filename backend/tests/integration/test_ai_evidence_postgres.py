from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from django.db import connection, transaction
from django.utils import timezone

from analysis.evidence import EvidenceBundle, InstrumentEvidence
from analysis.models import AIAnalysisRun, InputSnapshot
from analysis.persistence import EffectiveRunConfig, RouteSnapshot, freeze_inputs
from jobs.models import Job

pytestmark = pytest.mark.integration


def test_frozen_inputs_and_caller_checkpoint_share_postgres_transaction():
    assert connection.vendor == "postgresql"
    now = timezone.now()
    execution_id = uuid4()
    job = Job.objects.create(
        job_type="FULL_ANALYSIS",
        status=Job.Status.RUNNING,
        active_execution_id=execution_id,
        active_message_id=uuid4(),
        request_idempotency_key=uuid4(),
        request_hash=uuid4().hex,
    )
    instrument = InstrumentEvidence(
        id=uuid4(), ticker="AAPL", venue="XNAS", currency="USD", kind="STOCK", timezone="UTC"
    )
    inputs = EvidenceBundle(
        mode="FULL",
        instrument=instrument,
        interval="1D",
        requested_from=now - timedelta(days=3),
        requested_to=now,
        coverage="UNKNOWN",
        facts=(),
        selected_indicators={"sma": {"period": 2}},
        algorithm_versions={"sma": "1.0.0"},
    )
    config = EffectiveRunConfig(
        selected_roles=("technical",),
        routing_version="route-1",
        prompt_version="prompt-1",
        routes={
            "technical": RouteSnapshot(
                primary="test", temperature=Decimal(0), max_output_tokens=150
            )
        },
    )

    def fence() -> None:
        current = Job.objects.select_for_update().get(pk=job.id)
        if current.status != Job.Status.RUNNING or current.active_execution_id != execution_id:
            raise ValueError("execution fenced")

    with pytest.raises(RuntimeError, match="checkpoint failed"), transaction.atomic():
        freeze_inputs(job.id, inputs, config, fence=fence)
        raise RuntimeError("checkpoint failed")

    assert not InputSnapshot.objects.filter(instrument_id=instrument.id).exists()
    frozen = freeze_inputs(job.id, inputs, config, fence=fence)
    Job.objects.filter(pk=job.id).update(active_execution_id=uuid4())
    with pytest.raises(ValueError, match="execution fenced"):
        freeze_inputs(job.id, inputs, config, fence=fence)
    assert list(AIAnalysisRun.objects.filter(job_id=job.id)) == [frozen]
    assert InputSnapshot.objects.filter(instrument_id=instrument.id).count() == 1
