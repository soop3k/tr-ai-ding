from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from analysis.capture import CaptureService, CandleBatch, FullCaptureRequest, calculate_indicators
from analysis.evidence import (
    CandleEvidence,
    FactEvidence,
    FrozenTechnical,
    IndicatorEvidence,
    InstrumentEvidence,
)
from analysis.results import InvalidReport, validate_agent_result

pytestmark = pytest.mark.unit
START = datetime(2026, 12, 1, tzinfo=timezone.utc)
END = START + timedelta(days=5)
INSTRUMENT = InstrumentEvidence(
    id=uuid4(), ticker="AAPL", venue="XNAS", currency="USD", kind="STOCK", timezone="UTC"
)


def candle(day: int, *, feed: str = "IEX") -> CandleEvidence:
    opened = START + timedelta(days=day)
    return CandleEvidence(
        open_time=opened,
        close_time=opened + timedelta(hours=8),
        open=Decimal(101),
        high=Decimal(102 + day),
        low=Decimal(100),
        close=Decimal(101 + day),
        volume=None,
        provider="ALPACA",
        provider_symbol="AAPL",
        feed=feed,
        adjustment="RAW",
        price_basis="TRADE",
        currency="USD",
        adapter_version="1",
        fetched_at=END,
    )


class MarketReader:
    def __init__(self, *, batch=None):
        self.batch = batch or CandleBatch(candles=(candle(0),), coverage="PARTIAL")
        self.imports: list[FullCaptureRequest] = []

    def instrument(self, instrument_id):
        assert instrument_id == INSTRUMENT.id
        return INSTRUMENT

    def candles(self, request):
        if self.imports:
            return CandleBatch(candles=(candle(0), candle(1), candle(2)), coverage="COMPLETE")
        return self.batch

    def acquire_missing(self, request):
        self.imports.append(request)

    def facts(self, instrument_id):
        assert instrument_id == INSTRUMENT.id
        return (
            FactEvidence(
                kind="fundamental",
                field="market_cap",
                availability="UNSUPPORTED",
                value=None,
            ),
        )


class TechnicalReader:
    def __init__(self, inputs):
        self.inputs = inputs

    def completed(self, run_id):
        assert run_id == self.inputs.run_id
        return self.inputs


def technical():
    return FrozenTechnical(
        run_id=uuid4(),
        snapshot_id=uuid4(),
        instrument_id=INSTRUMENT.id,
        snapshot_hash="f" * 64,
        interval="1D",
        requested_from=START,
        requested_to=END,
        candles=({"open_time": "2026-12-01T00:00:00Z", "close": "101"},),
        provenance={"closed_only": True, "routes": [{"feed": "IEX"}]},
        config_version="technical-1",
        algorithm_versions={"sma": "1"},
        selected_indicators={"sma": {"period": 2}},
        indicators=(
            IndicatorEvidence(
                key="sma",
                version="1",
                status="available",
                unit="price",
                parameters={"period": 2},
                values=({"timestamp": "2026-12-02T00:00:00Z", "value": "101.5"},),
            ),
        ),
    )


def test_ai_only_reuses_exact_technical_evidence_and_checks_instrument():
    previous = technical()
    market = MarketReader()
    service = CaptureService(market=market, technical=TechnicalReader(previous))

    evidence = service.ai_only(INSTRUMENT.id, previous.run_id)
    assert evidence.technical_source == previous
    assert evidence.evidence_refs == {"technical:sma"}
    assert market.imports == []
    with pytest.raises(ValueError, match="different instrument"):
        service.ai_only(uuid4(), previous.run_id)


def test_full_imports_only_through_missing_data_boundary_and_freezes_compatible_inputs():
    request = FullCaptureRequest(
        instrument_id=INSTRUMENT.id,
        interval="1D",
        start=START,
        end=END,
        indicators={"sma": {"period": 2}},
    )
    market = MarketReader()
    evidence = CaptureService(market=market, technical=TechnicalReader(technical())).full(request)

    assert market.imports == [request]
    assert len(evidence.candles) == 3
    assert not evidence.indicators
    assert calculate_indicators(evidence)[0].values[-1]["value"] == "102.5"
    assert evidence.facts[0].availability == "UNSUPPORTED"
    assert "fundamental:market_cap" not in evidence.evidence_refs

    complete = MarketReader(batch=CandleBatch(candles=(candle(0),), coverage="COMPLETE"))
    CaptureService(market=complete, technical=TechnicalReader(technical())).full(request)
    assert complete.imports == []

    mixed = MarketReader(
        batch=CandleBatch(candles=(candle(0), candle(1, feed="SIP")), coverage="COMPLETE")
    )
    with pytest.raises(ValueError, match="incompatible candle"):
        CaptureService(market=mixed, technical=TechnicalReader(technical())).full(request)


def agent(ref: str, *, summary: str = "The observed average increased.") -> str:
    return json.dumps(
        {
            "schema_version": "1",
            "role": "technical",
            "summary": summary,
            "trend": "UP",
            "observations": [{"text": "The average increased.", "evidence_refs": [ref]}],
        }
    )


@pytest.mark.parametrize(
    "raw",
    [
        agent("fundamental:market_cap"),
        agent("technical:sma", summary="You should buy AAPL now"),
        agent("technical:sma", summary="Rekomendacja: kup akcje"),
        '{"schema_version":"1","unexpected":"hidden reasoning"}',
        "not-json",
    ],
)
def test_invalid_or_disallowed_model_outputs_are_not_published(raw: str):
    previous = technical()
    evidence = CaptureService(market=MarketReader(), technical=TechnicalReader(previous)).ai_only(
        INSTRUMENT.id, previous.run_id
    )
    with pytest.raises(InvalidReport, match="LLM_OUTPUT_INVALID") as error:
        validate_agent_result(raw, role="technical", evidence=evidence)
    assert raw not in str(error.value)


def test_valid_agent_report_preserves_evidence_and_missing_facts():
    previous = technical()
    evidence = CaptureService(market=MarketReader(), technical=TechnicalReader(previous)).ai_only(
        INSTRUMENT.id, previous.run_id
    )
    result = validate_agent_result(agent("technical:sma"), role="technical", evidence=evidence)
    assert result.observations[0].evidence_refs == ("technical:sma",)


def test_quote_and_fundamental_normalization_preserves_unknown_and_not_applicable():
    from analysis.adapters import market_facts

    facts = {
        row.ref: row
        for row in market_facts(
            quote={
                "source": "ALPACA",
                "provider_symbol": "AAPL",
                "provider_venue": "XNAS",
                "feed": "iex",
                "currency": "USD",
                "price": "120.50",
                "bid": None,
                "ask": None,
                "as_of": None,
                "price_basis": "BID_ASK_MIDPOINT",
                "freshness": "UNKNOWN",
                "field_availability": {"price": "AVAILABLE", "bid": "MISSING", "ask": "MISSING"},
            },
            fundamentals=None,
            fundamentals_missing="NOT_APPLICABLE",
            captured_at=END,
        )
    }
    assert facts["quote:price"].value == "120.50"
    assert facts["quote:price"].as_of is None
    assert facts["quote:price"].freshness == "UNKNOWN"
    assert facts["quote:bid"].availability == "MISSING"
    assert facts["fundamental:market_cap"].availability == "NOT_APPLICABLE"
    assert facts["fundamental:market_cap"].value is None
