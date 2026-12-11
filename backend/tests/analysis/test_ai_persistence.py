from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction

from analysis.capture import calculate_indicators
from analysis.evidence import CandleEvidence, EvidenceBundle, InstrumentEvidence
from analysis.models import AgentEffect, InputSnapshot
from analysis.persistence import (
    EffectConflict,
    EffectiveRunConfig,
    RouteSnapshot,
    finalize_report,
    freeze_inputs,
    load_agent_result,
    load_snapshot,
    persist_agent_result,
    persist_technical_effect,
    report_evidence,
)
from analysis.results import InvalidReport

pytestmark = [pytest.mark.unit, pytest.mark.django_db]


def _snapshot() -> EvidenceBundle:
    start = datetime(2026, 12, 1, tzinfo=timezone.utc)
    end = start + timedelta(days=3)
    rows = tuple(
        CandleEvidence(
            open_time=opened,
            close_time=opened + timedelta(hours=8),
            open=Decimal(101),
            high=Decimal(103),
            low=Decimal(100),
            close=Decimal(101 + index),
            volume=None,
            provider="ALPACA",
            provider_symbol="AAPL",
            feed="iex",
            adjustment="raw",
            price_basis="trade",
            currency="USD",
            adapter_version="1",
            fetched_at=end,
        )
        for index in range(2)
        for opened in (start + timedelta(days=index),)
    )
    return EvidenceBundle(
        mode="FULL",
        instrument=InstrumentEvidence(
            id=uuid4(), ticker="AAPL", venue="XNAS", timezone="UTC", currency="USD", kind="STOCK"
        ),
        coverage="COMPLETE",
        interval="1D",
        requested_from=start,
        requested_to=end,
        candles=rows,
        facts=(),
        selected_indicators={"sma": {"period": 2}},
        algorithm_versions={"sma": "1.0.0"},
    )


def _config(*roles) -> EffectiveRunConfig:
    return EffectiveRunConfig(
        selected_roles=roles,
        routing_version="route-1",
        prompt_version="prompt-1",
        routes={
            role: RouteSnapshot(primary="test", temperature=Decimal(0), max_output_tokens=150)
            for role in roles
        },
    )


def _check_fence() -> None:
    assert transaction.get_connection().in_atomic_block


def _report(role="technical", summary="Observed technical values"):
    return json.dumps(
        {
            "schema_version": "1",
            "role": role,
            "summary": summary,
            "observations": (
                [
                    {
                        "text": "Average calculated from frozen inputs",
                        "evidence_refs": ["technical:sma"],
                    }
                ]
                if role != "fundamental"
                else []
            ),
        }
    )


def test_append_only_frozen_input_and_same_job_replay_conflict():
    job = uuid4()
    source = _snapshot()
    config = _config("technical")
    run = freeze_inputs(job, source, config, fence=_check_fence)
    assert load_snapshot(job) == source
    assert freeze_inputs(job, source, config, fence=_check_fence).id == run.id
    assert InputSnapshot.objects.count() == 1
    with pytest.raises(EffectConflict):
        freeze_inputs(
            job, source.model_copy(update={"coverage": "UNKNOWN"}), config, fence=_check_fence
        )
    row = run.input_snapshot
    with pytest.raises(ValidationError):
        InputSnapshot.objects.filter(pk=row.pk).update(content_hash="bad")
    with pytest.raises(ValidationError):
        row.delete()
    with pytest.raises(ValidationError):
        InputSnapshot.objects.bulk_create(
            [row], update_conflicts=True, unique_fields=("id",), update_fields=("content_hash",)
        )


def test_accepted_agent_and_final_are_idempotent_and_fenced():
    job = uuid4()
    source = _snapshot()
    run = freeze_inputs(job, source, _config("technical"), fence=_check_fence)
    indicators = calculate_indicators(source)
    persist_technical_effect(job, indicators, fence=_check_fence)
    assert report_evidence(job).indicators == indicators
    assert not load_snapshot(job).indicators

    def stale() -> None:
        raise RuntimeError("stale fence")

    with pytest.raises(RuntimeError, match="stale fence"):
        persist_agent_result(job, "technical", _report(), effective_model="test", fence=stale)
    assert not AgentEffect.objects.filter(run=run).exists()
    accepted = persist_agent_result(
        job, "technical", _report(), effective_model="test", fence=_check_fence
    )
    assert load_agent_result(job, "technical").id == accepted.id
    assert (
        persist_agent_result(
            job, "technical", _report(), effective_model="test", fence=_check_fence
        ).id
        == accepted.id
    )
    with pytest.raises(EffectConflict):
        persist_agent_result(
            job,
            "technical",
            _report(summary="Different output"),
            effective_model="test",
            fence=_check_fence,
        )
    report = finalize_report(job, fence=_check_fence)
    assert report.validated_report["scope"] == "EXPLICIT_SUBSET"
    assert report.validated_report["evidence_refs"] == ["technical:sma"]
    assert finalize_report(job, fence=_check_fence).id == report.id


def test_synthesis_cannot_publish_until_every_required_role_has_accepted_output():
    job = uuid4()
    source = _snapshot()
    freeze_inputs(job, source, _config("technical", "fundamental", "synthesis"), fence=_check_fence)
    persist_technical_effect(job, calculate_indicators(source), fence=_check_fence)
    persist_agent_result(job, "technical", _report(), effective_model="test", fence=_check_fence)
    with pytest.raises(InvalidReport):
        persist_agent_result(
            job, "synthesis", _report("synthesis"), effective_model="test", fence=_check_fence
        )
    with pytest.raises(InvalidReport):
        finalize_report(job, fence=_check_fence)
    assert load_agent_result(job, "technical") is not None
    persist_agent_result(
        job, "fundamental", _report("fundamental"), effective_model="test", fence=_check_fence
    )
    persist_agent_result(
        job, "synthesis", _report("synthesis"), effective_model="test", fence=_check_fence
    )
    assert finalize_report(job, fence=_check_fence).validated_report["scope"] == "FULL"
