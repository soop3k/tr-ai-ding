"""Application ports and deterministic capture/calculation for AI analysis."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from pydantic import Field, JsonValue, StrictInt, model_validator

from analysis.evidence import (
    MAX_CANDLES,
    MAX_INDICATORS,
    CandleEvidence,
    Coverage,
    EvidenceBundle,
    FactEvidence,
    FrozenModel,
    FrozenTechnical,
    Identifier,
    IndicatorEvidence,
    InstrumentEvidence,
    Interval,
    UtcDatetime,
)
from technical_analysis.indicators import Candle, calculate, get_indicator

_UTC = timezone.utc


class FullCaptureRequest(FrozenModel):
    instrument_id: UUID
    interval: Interval
    start: UtcDatetime
    end: UtcDatetime
    indicators: dict[Identifier, dict[Identifier, StrictInt]] = Field(
        min_length=1, max_length=MAX_INDICATORS
    )

    @model_validator(mode="after")
    def valid_request(self) -> FullCaptureRequest:
        if self.start >= self.end:
            raise ValueError("invalid full-analysis input range")
        validate_indicators(self.indicators)
        return self


class CandleBatch(FrozenModel):
    candles: tuple[CandleEvidence, ...] = Field(max_length=MAX_CANDLES)
    coverage: Coverage


class MarketEvidenceReader(Protocol):
    def instrument(self, instrument_id: UUID) -> InstrumentEvidence: ...

    def candles(self, request: FullCaptureRequest) -> CandleBatch: ...

    def acquire_missing(self, request: FullCaptureRequest) -> None:
        """Use shared provider admission and fetch only verified missing compatible sessions."""
        ...

    def facts(self, instrument_id: UUID) -> tuple[FactEvidence, ...]: ...


class TechnicalEvidenceReader(Protocol):
    def completed(self, run_id: UUID) -> FrozenTechnical | None:
        """Read a completed 1C run and its preserved inputs and outputs, without recalculation."""
        ...


class CaptureService:
    def __init__(self, *, market: MarketEvidenceReader, technical: TechnicalEvidenceReader) -> None:
        self._market = market
        self._technical = technical

    def ai_only(self, instrument_id: UUID, technical_run_id: UUID) -> EvidenceBundle:
        source = self._technical.completed(technical_run_id)
        if source is None or source.run_id != technical_run_id:
            raise ValueError("completed technical evidence not found")
        if source.instrument_id != instrument_id:
            raise ValueError("technical evidence belongs to a different instrument")
        return EvidenceBundle(
            mode="AI_ONLY",
            instrument=self._market.instrument(instrument_id),
            interval=source.interval,
            requested_from=source.requested_from,
            requested_to=source.requested_to,
            coverage="UNKNOWN",
            technical_source=source,
            indicators=source.indicators,
            selected_indicators=source.selected_indicators,
            algorithm_versions=source.algorithm_versions,
            facts=_normalized_facts(self._market.facts(instrument_id)),
        )

    def full(self, request: FullCaptureRequest) -> EvidenceBundle:
        instrument = self._market.instrument(request.instrument_id)
        current = self._market.candles(request)
        # Reject a mixed series before any external acquisition; a full run must use one series.
        _require_series(current, instrument)
        if current.coverage != "COMPLETE":
            previous_series = current.candles[0].series_key if current.candles else None
            self._market.acquire_missing(request)
            current = self._market.candles(request)
            if (
                previous_series
                and current.candles
                and current.candles[0].series_key != previous_series
            ):
                raise ValueError("incompatible candle series after acquisition")
        return EvidenceBundle(
            mode="FULL",
            instrument=instrument,
            interval=request.interval,
            requested_from=request.start,
            requested_to=request.end,
            coverage=current.coverage,
            candles=current.candles,
            facts=_normalized_facts(self._market.facts(request.instrument_id)),
            selected_indicators=validate_indicators(request.indicators),
            algorithm_versions={
                key: get_indicator(key).algorithm_version for key in request.indicators
            },
        )


def _require_series(batch: CandleBatch, instrument: InstrumentEvidence) -> None:
    if batch.candles and (
        batch.candles[0].currency != instrument.currency
        or len({bar.series_key for bar in batch.candles}) != 1
    ):
        raise ValueError("incompatible candle series")


def _normalized_facts(facts: tuple[FactEvidence, ...]) -> tuple[FactEvidence, ...]:
    return tuple(sorted(facts, key=lambda fact: fact.ref))


def validate_indicators(selection: dict[str, dict[str, int]]) -> dict[str, dict[str, int]]:
    try:
        # 1C owns parameter validation/defaults. An empty series has no effects or readings.
        return {
            key: dict(calculate(key, (), params).parameters)
            for key, params in sorted(selection.items())
        }
    except KeyError:
        raise ValueError("unsupported indicator") from None


def calculate_indicators(evidence: EvidenceBundle) -> tuple[IndicatorEvidence, ...]:
    """Reuse the 1C pure registry on the already-persisted full input snapshot."""
    if evidence.mode != "FULL":
        raise ValueError("AI-only evidence must not be recalculated")
    candles = tuple(
        Candle(item.open_time, item.high, item.low, item.close, item.volume)
        for item in evidence.candles
    )
    outputs: list[IndicatorEvidence] = []
    for key, parameters in sorted(evidence.selected_indicators.items()):
        result = calculate(key, candles, parameters)
        if result.algorithm_version != evidence.algorithm_versions[key]:
            raise ValueError("frozen indicator versions are unavailable")
        outputs.append(
            IndicatorEvidence(
                key=result.key,
                version=result.algorithm_version,
                status="available" if result.status == "available" else "insufficient_data",
                unit=result.unit,
                parameters=dict(result.parameters),
                values=tuple(
                    {
                        "timestamp": point.timestamp.astimezone(_UTC).isoformat(),
                        "value": _computed_value(point.value),
                        "components": {
                            name: _computed_value(value) for name, value in point.components.items()
                        },
                    }
                    for point in result.values
                ),
            )
        )
    return tuple(outputs)


def _computed_value(value: Decimal | datetime | None) -> JsonValue:
    if value is None:
        return None
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise ValueError("indicator value must be finite")
        return format(value, "f")
    return value.astimezone(_UTC).isoformat()
