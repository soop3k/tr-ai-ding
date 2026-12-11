"""Versioned, deterministic data transferred through the analysis input ports."""

from __future__ import annotations

from datetime import timezone
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    model_validator,
)

MAX_CANDLES = 5000
MAX_INDICATORS = 12
Identifier = Annotated[str, Field(min_length=1, max_length=64, pattern=r"^[a-zA-Z0-9._:/-]+$")]
UtcDatetime = Annotated[AwareDatetime, AfterValidator(lambda value: value.astimezone(timezone.utc))]
Interval = Literal["5m", "15m", "1h", "1D"]
Mode = Literal["AI_ONLY", "FULL"]
Coverage = Literal["COMPLETE", "PARTIAL", "UNKNOWN"]
Role = Literal["technical", "fundamental", "synthesis"]
ROLES: tuple[Role, ...] = ("technical", "fundamental", "synthesis")
Availability = Literal["AVAILABLE", "MISSING", "UNSUPPORTED", "NOT_APPLICABLE"]
FactField = Literal["price", "bid", "ask", "market_cap", "sector", "industry"]
_MONEY_FACTS = frozenset(("price", "bid", "ask", "market_cap"))
PositiveAmount = Annotated[Decimal, Field(gt=0, allow_inf_nan=False)]
Volume = Annotated[Decimal, Field(ge=0, allow_inf_nan=False)]


class FrozenModel(BaseModel):
    # Models reject unknown fields rather than retaining arbitrary vendor/secret data.
    model_config = ConfigDict(frozen=True, extra="forbid")


class InstrumentEvidence(FrozenModel):
    id: UUID
    ticker: Identifier
    venue: Identifier
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    kind: Literal["STOCK", "ETF"]
    timezone: Identifier


class CandleEvidence(FrozenModel):
    """A closed, normalized bar with the exact provenance used by the calculation."""

    open_time: UtcDatetime
    close_time: UtcDatetime
    open: PositiveAmount
    high: PositiveAmount
    low: PositiveAmount
    close: PositiveAmount
    volume: Volume | None
    provider: Identifier
    provider_symbol: Identifier
    feed: Identifier
    adjustment: Identifier
    price_basis: Identifier
    currency: Annotated[str, Field(pattern=r"^[A-Z]{3}$")]
    adapter_version: Identifier
    fetched_at: UtcDatetime
    delayed: bool = False
    stale: bool = False
    quality_flags: tuple[Identifier, ...] = Field(default=(), max_length=16)

    @model_validator(mode="after")
    def valid_closed_bar(self) -> CandleEvidence:
        if (
            self.close_time <= self.open_time
            or self.fetched_at < self.close_time
            or self.low > min(self.open, self.close)
            or self.high < max(self.open, self.close)
        ):
            raise ValueError("invalid closed candle")
        return self

    @property
    def series_key(self) -> tuple[str, ...]:
        return self.provider, self.feed, self.adjustment, self.price_basis, self.currency


class FactEvidence(FrozenModel):
    """One normalized quote/fundamentals value, or an explicit reason it is absent."""

    kind: Literal["quote", "fundamental"]
    field: FactField
    availability: Availability
    value: Annotated[str, Field(max_length=128)] | None
    source: Identifier | None = None
    provider_symbol: Identifier | None = None
    provider_venue: Identifier | None = None
    feed: Identifier | None = None
    currency: Identifier | None = None
    unit: Identifier | None = None
    methodology: Identifier | None = None
    as_of: UtcDatetime | None = None
    captured_at: UtcDatetime | None = None
    freshness: Literal["FRESH", "STALE", "UNKNOWN"] = "UNKNOWN"
    delayed: bool | None = None

    @model_validator(mode="after")
    def valid_fact(self) -> FactEvidence:
        if (self.kind == "quote") != (self.field in ("price", "bid", "ask")):
            raise ValueError("field does not belong to this evidence category")
        present = self.availability == "AVAILABLE"
        if present:
            if not self.value or not self.source:
                raise ValueError("available evidence requires a value and source")
            if self.field in _MONEY_FACTS:
                if not self.currency:
                    raise ValueError("available monetary evidence requires a currency")
                try:
                    amount = Decimal(self.value)
                    if not amount.is_finite() or amount <= 0:
                        raise ValueError
                except ArithmeticError as error:
                    raise ValueError("invalid monetary evidence") from error
        elif self.value is not None:
            raise ValueError("unavailable evidence cannot contain a value")
        if self.as_of is None and self.freshness != "UNKNOWN":
            raise ValueError("undated evidence cannot claim freshness")
        return self

    @property
    def ref(self) -> str:
        return f"{self.kind}:{self.field}"


class IndicatorEvidence(FrozenModel):
    key: Identifier
    version: Identifier
    status: Literal["available", "insufficient_data"]
    unit: Identifier
    parameters: dict[Identifier, int]
    values: tuple[dict[str, JsonValue], ...] = Field(max_length=MAX_CANDLES)

    @property
    def ref(self) -> str:
        return f"technical:{self.key}"

    @property
    def has_values(self) -> bool:
        if self.status != "available":
            return False
        for row in self.values:
            components = row.get("components")
            if row.get("value") is not None or (
                isinstance(components, dict)
                and any(
                    item is not None and not name.endswith("_timestamp")
                    for name, item in components.items()
                )
            ):
                return True
        return False


class FrozenTechnical(FrozenModel):
    """Exact immutable technical read; unavailable runs never reach this port."""

    run_id: UUID
    snapshot_id: UUID
    instrument_id: UUID
    snapshot_hash: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    interval: Interval
    requested_from: UtcDatetime
    requested_to: UtcDatetime
    candles: tuple[dict[str, JsonValue], ...] = Field(max_length=MAX_CANDLES)
    provenance: dict[str, JsonValue]
    config_version: Identifier
    algorithm_versions: dict[Identifier, Identifier]
    selected_indicators: dict[Identifier, dict[Identifier, int]] = Field(max_length=MAX_INDICATORS)
    indicators: tuple[IndicatorEvidence, ...] = Field(max_length=MAX_INDICATORS)


class EvidenceBundle(FrozenModel):
    schema_version: Literal["1"] = "1"
    mode: Mode
    instrument: InstrumentEvidence
    interval: Interval
    requested_from: UtcDatetime
    requested_to: UtcDatetime
    coverage: Coverage
    facts: tuple[FactEvidence, ...] = Field(max_length=6)
    candles: tuple[CandleEvidence, ...] = Field(default=(), max_length=MAX_CANDLES)
    technical_source: FrozenTechnical | None = None
    indicators: tuple[IndicatorEvidence, ...] = Field(default=(), max_length=MAX_INDICATORS)
    selected_indicators: dict[Identifier, dict[Identifier, int]] = Field(max_length=MAX_INDICATORS)
    algorithm_versions: dict[Identifier, Identifier]

    @model_validator(mode="after")
    def consistent_inputs(self) -> EvidenceBundle:
        if self.requested_from >= self.requested_to:
            raise ValueError("invalid evidence range")
        if len({fact.ref for fact in self.facts}) != len(self.facts):
            raise ValueError("evidence fact keys must be unique")
        if len({indicator.ref for indicator in self.indicators}) != len(self.indicators):
            raise ValueError("technical evidence keys must be unique")
        if self.mode == "AI_ONLY":
            source = self.technical_source
            if (
                source is None
                or source.instrument_id != self.instrument.id
                or source.interval != self.interval
                or source.requested_from != self.requested_from
                or source.requested_to != self.requested_to
                or source.indicators != self.indicators
                or self.candles
                or source.algorithm_versions != self.algorithm_versions
                or source.selected_indicators != self.selected_indicators
            ):
                raise ValueError(
                    "AI-only evidence must reuse its exact same-instrument technical run"
                )
        elif self.technical_source is not None:
            raise ValueError("full analysis calculates from its own captured inputs")
        if self.candles:
            if (
                self.candles[0].currency != self.instrument.currency
                or len({candle.series_key for candle in self.candles}) != 1
            ):
                raise ValueError("incompatible candle series")
            if any(
                left.open_time >= right.open_time
                for left, right in zip(self.candles, self.candles[1:])
            ) or any(
                bar.open_time < self.requested_from or bar.close_time > self.requested_to
                for bar in self.candles
            ):
                raise ValueError("closed candles must be ordered within the requested range")
        return self

    @property
    def evidence_refs(self) -> set[str]:
        return {item.ref for item in self.indicators if item.has_values} | {
            item.ref for item in self.facts if item.availability == "AVAILABLE"
        }

    @property
    def limitations(self) -> tuple[str, ...]:
        facts = tuple(
            f"{item.ref}:{item.availability}" for item in self.facts if item.value is None
        )
        indicators = tuple(
            f"{item.ref}:INSUFFICIENT_DATA" for item in self.indicators if not item.has_values
        )
        coverage = () if self.coverage == "COMPLETE" else (f"candle_coverage:{self.coverage}",)
        return facts + indicators + coverage
