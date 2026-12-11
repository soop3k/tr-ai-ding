"""Translate bounded application market reads and gap acquisition to analysis evidence."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from django.utils import timezone

from analysis.adapters import market_facts
from analysis.capture import CandleBatch, FullCaptureRequest
from analysis.evidence import MAX_CANDLES, CandleEvidence, FactEvidence, InstrumentEvidence
from market_data.analysis_port import (
    AnalysisWindow,
    analysis_bars,
    analysis_facts,
    analysis_instrument,
    fill_analysis_gaps,
)
from market_data.provider_port import Interval


def _window(request: FullCaptureRequest) -> AnalysisWindow:
    return AnalysisWindow(
        request.instrument_id,
        Interval(request.interval),
        request.start,
        request.end,
        MAX_CANDLES,
    )


class AnalysisMarketAdapter:
    def __init__(self, fence: Callable[[], None], active: Callable[[], None]) -> None:
        self._fence = fence
        self._active = active

    def instrument(self, instrument_id: UUID) -> InstrumentEvidence:
        return InstrumentEvidence.model_validate(analysis_instrument(instrument_id))

    def candles(self, request: FullCaptureRequest) -> CandleBatch:
        bars = analysis_bars(_window(request))
        return CandleBatch(
            candles=tuple(CandleEvidence.model_validate(row) for row in bars.rows),
            coverage=bars.coverage,
        )

    def acquire_missing(self, request: FullCaptureRequest) -> None:
        self._active()
        fill_analysis_gaps(_window(request), fence=self._fence)

    def facts(self, instrument_id: UUID) -> tuple[FactEvidence, ...]:
        self._active()
        facts = analysis_facts(instrument_id)
        return market_facts(
            quote=facts.quote,
            fundamentals=facts.fundamentals,
            captured_at=timezone.now(),
            quote_missing="UNSUPPORTED" if facts.quote_unsupported else "MISSING",
            fundamentals_missing="UNSUPPORTED" if facts.fundamentals_unsupported else "MISSING",
        )
