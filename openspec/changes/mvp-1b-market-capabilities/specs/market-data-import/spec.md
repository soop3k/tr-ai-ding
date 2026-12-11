# Spec Delta

## Purpose

Defines the durable, provenance-aware import behavior shared by the approved market-data providers.

## ADDED Requirements

### Requirement: Import and persist OHLCV candles

The system SHALL import and persist validated OHLCV candles through the shared market-data provider contract, using a compatible configured fallback when the primary source cannot satisfy the request. The completed job SHALL report requested and actual coverage, inserted or updated counts, missing data and bounded issues, plus the provider actually used.

#### Scenario: Fallback import succeeds

- **WHEN** a registered instrument has compatible mappings for Yahoo and Twelve Data and Yahoo is unavailable
- **THEN** the import uses Twelve Data within its capability limits, persists normalized candles without duplicate natural keys, and reports Twelve Data as the source

#### Scenario: No compatible fallback exists

- **WHEN** the primary provider fails and no configured compatible provider can satisfy the request
- **THEN** the job finishes with a typed safe error and persists no fabricated candles
