# technical-analysis Specification

## Purpose

Compute bounded technical indicators from immutable market-data snapshots and expose the stored inputs, parameterized results, and execution evidence.

## Requirements

### Requirement: deterministic bounded indicators
The system MUST calculate the supported technical indicators (SMA, EMA, RSI, MACD, ATR, volume mean/relative volume, support/resistance) from validated, ordered, closed-candle inputs using versioned deterministic algorithms and bounded parameters. It MUST NOT invoke an LLM or emit trading recommendations/signals.

#### Scenario: calculate supported indicators
- **WHEN** a valid request has enough compatible closed candles for its selected indicators
- **THEN** the system returns structured values/series, units, timestamps, effective parameters, algorithm versions, quality, and input evidence references

#### Scenario: insufficient observations
- **WHEN** the requested indicators lack the required observations or valid denominator
- **THEN** the run exposes an explicit insufficient/unavailable status and does not fabricate zero, NaN, Infinity, candles, or a successful recommendation

#### Scenario: invalid parameter or unsupported indicator
- **WHEN** a request contains an unknown indicator or parameter outside its published bounds
- **THEN** the API returns bounded validation Problem Details and no calculation result is persisted

### Requirement: immutable reproducible input snapshot
The system MUST freeze the exact normalized closed-candle inputs, canonical instrument/interval/range, source and feed provenance, selected indicators/parameters, and algorithm versions used for a technical run. A later run or market-data update MUST NOT alter a prior snapshot or result.

#### Scenario: acquire missing closed candles before calculation
- **WHEN** a technical run requests a range without sufficient cached closed candles
- **THEN** the same job checks coverage and uses the existing bounded market-data path to fetch compatible missing candles before freezing its inputs
- **AND** the UI shows the acquisition stage and reports unavailable provider data or insufficient observations without substituting a different series

#### Scenario: run again with changed parameters
- **WHEN** a user submits a new technical run with changed parameters after a prior run
- **THEN** the new run references its own immutable input/config snapshot while the prior snapshot and result remain byte-for-byte unchanged

#### Scenario: repeated command
- **WHEN** the same idempotency key and request are submitted again
- **THEN** the existing accepted job/result identity is returned without duplicate calculation effects; reusing the key with a different request is rejected

### Requirement: manual technical job and UI-16 result
The system MUST execute a manual TECHNICAL_ANALYSIS through existing job/workflow infrastructure, provide bounded read APIs for its result and snapshot, and let UI-16 display status, structured results and evidence without implying unavailable data is zero.

#### Scenario: run and inspect
- **WHEN** a user selects an instrument, interval/range and supported indicators in UI-16 and submits
- **THEN** the UI follows the actual asynchronous job and displays its terminal status, values, units, timestamps, parameters, quality and snapshot/evidence links

#### Scenario: insufficient input in UI
- **WHEN** the selected market data is insufficient or unavailable
- **THEN** UI-16 shows the explicit limitation and no fabricated result, while preserving any prior run
