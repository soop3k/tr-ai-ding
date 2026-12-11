"""Translate bounded public market/technical reads into analysis evidence."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from uuid import UUID

from analysis.evidence import (
    MAX_CANDLES,
    Availability,
    FactEvidence,
    FactField,
    FrozenTechnical,
)
from technical_analysis.application import run_payload, snapshot_payload


class TechnicalReadAdapter:
    """Read immutable 1C records through their public application services."""

    def completed(self, run_id: UUID) -> FrozenTechnical | None:
        run = run_payload(run_id)
        if run is None or run["status"] != "COMPLETED":
            return None
        snapshot = snapshot_payload(run_id, limit=MAX_CANDLES)
        if snapshot is None or snapshot["id"] != run["snapshot_id"]:
            return None
        if snapshot["total"] != len(snapshot["candles"]) or any(
            row["values_truncated"] for row in run["results"]
        ):
            raise ValueError("technical evidence exceeds analysis bounds")
        return FrozenTechnical.model_validate(
            {
                "run_id": run_id,
                "snapshot_id": snapshot["id"],
                "instrument_id": snapshot["instrument_id"],
                "snapshot_hash": snapshot["content_hash"],
                "interval": snapshot["interval"],
                "requested_from": snapshot["requested_from"],
                "requested_to": snapshot["requested_to"],
                "candles": snapshot["candles"],
                "provenance": snapshot["provenance"],
                "selected_indicators": snapshot["indicators"],
                "algorithm_versions": snapshot["algorithm_versions"],
                "config_version": snapshot["config_version"],
                "indicators": [
                    {
                        "key": row["indicator"],
                        "version": row["algorithm_version"],
                        "status": row["status"],
                        "parameters": row["parameters"],
                        "unit": row["unit"],
                        "values": row["values"],
                    }
                    for row in run["results"]
                ],
            }
        )


def market_facts(
    *,
    quote: Mapping[str, object] | None,
    fundamentals: Mapping[str, object] | None,
    captured_at: datetime,
    quote_missing: Availability = "MISSING",
    fundamentals_missing: Availability = "MISSING",
) -> tuple[FactEvidence, ...]:
    """Capture only approved normalized fields and preserve honest source limitations."""
    quote_fields: tuple[FactField, ...] = ("price", "bid", "ask")
    fundamental_fields: tuple[FactField, ...] = ("market_cap", "sector", "industry")
    return tuple(
        _fact("quote", field, quote, captured_at, quote_missing) for field in quote_fields
    ) + tuple(
        _fact("fundamental", field, fundamentals, captured_at, fundamentals_missing)
        for field in fundamental_fields
    )


def _as_mapping(value: object) -> Mapping[object, object]:
    return value if isinstance(value, Mapping) else {}


def _fact(
    kind: str,
    field: FactField,
    payload: Mapping[str, object] | None,
    captured_at: datetime,
    missing: Availability,
) -> FactEvidence:
    if payload is None:
        if missing == "AVAILABLE":
            raise ValueError("missing market reads cannot be available")
        return FactEvidence.model_validate(
            {
                "kind": kind,
                "field": field,
                "availability": missing,
                "value": None,
            }
        )
    availability = _as_mapping(payload.get("field_availability")).get(field, "MISSING")
    if availability not in ("AVAILABLE", "UNSUPPORTED", "MISSING", "NOT_APPLICABLE"):
        raise ValueError("invalid market field availability")
    if kind == "quote":
        raw_value = payload.get(field)
        unit = payload.get("currency")
        provenance: Mapping[object, object] = {}
    else:
        raw_value = _as_mapping(payload.get("values")).get(field)
        unit = _as_mapping(payload.get("units")).get(field)
        provenance = _as_mapping(_as_mapping(payload.get("field_provenance")).get(field))
    as_of = provenance.get("as_of", payload.get("as_of"))
    return FactEvidence.model_validate(
        {
            "kind": kind,
            "field": field,
            "availability": availability,
            "value": raw_value if availability == "AVAILABLE" else None,
            "source": provenance.get("source", payload.get("source")),
            "provider_symbol": payload.get("provider_symbol"),
            "provider_venue": payload.get("provider_venue"),
            "feed": payload.get("feed"),
            "currency": payload.get("currency"),
            "unit": unit or None,
            "methodology": payload.get("methodology", payload.get("price_basis")),
            "as_of": as_of,
            "captured_at": captured_at,
            "freshness": payload.get("freshness", "UNKNOWN") if as_of is not None else "UNKNOWN",
            "delayed": payload.get("delayed"),
        }
    )
