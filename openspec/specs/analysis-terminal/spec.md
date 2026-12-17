# analysis-terminal Specification

## Purpose

Provides a database-backed two-series analysis terminal where users can inspect candles, compare deterministic indicators, run explicit analyses, and reopen exact historical snapshots without lookahead or implicit external calls.

## Requirements

### Requirement: Read two independent candle series

The terminal SHALL display independently identified main and confirmation series with bounded cursor or time pagination, 500 initial candles per series, increasing response order, stable boundaries, and complete provenance.

#### Scenario: Load the terminal
- **WHEN** a registered instrument with persisted candles is opened
- **THEN** both configured series are read from PostgreSQL with OHLCV, source, feed, adjustment, currency, timezone, freshness, coverage, and pagination metadata

#### Scenario: Page older candles
- **WHEN** the client requests the next historical page
- **THEN** the response does not duplicate the boundary candle and previously returned candle values remain unchanged

#### Scenario: No history
- **WHEN** a requested series has no persisted candles
- **THEN** the terminal shows an explicit empty or unavailable state and does not call a provider or invent candles

### Requirement: Provide honest indicator layers and values

The terminal SHALL expose independent visibility and parameter settings for supported MVP-1 indicators, calculate previews from persisted compatible candles without creating jobs or snapshots, and identify warmup, insufficient, stale, and truncated states.

#### Scenario: Toggle a loaded layer
- **WHEN** a user changes visibility for a loaded indicator layer
- **THEN** only local presentation changes and no provider, LLM, job, or snapshot effect occurs

#### Scenario: Preview an indicator
- **WHEN** a user requests a technical preview for a series and valid parameters
- **THEN** deterministic Python values and algorithm/provenance metadata are returned without persisting an analysis run

### Requirement: Preserve exact snapshot and history semantics

The terminal SHALL distinguish current persisted data from immutable saved snapshots and list analysis history with stable identifiers, status, configuration, timestamps, and links.

#### Scenario: Open a snapshot
- **WHEN** a user selects a saved snapshot
- **THEN** the terminal displays the exact saved candles, parameters, values, and provenance without recalculating from current settings or appending future candles

#### Scenario: Missing paired history
- **WHEN** a historical run lacks a saved confirmation-series snapshot
- **THEN** the confirmation panel reports unavailable rather than combining it with current data

### Requirement: Keep actions explicit

The terminal SHALL expose separate manual actions for data refresh, technical analysis, and AI analysis; reads and technical previews SHALL not invoke an LLM.

#### Scenario: Run technical analysis
- **WHEN** a user submits a valid technical action
- **THEN** the existing asynchronous job path is used and the accepted job is linked to monitoring and history

#### Scenario: Run AI analysis
- **WHEN** a user explicitly submits AI analysis with valid evidence and budget
- **THEN** the existing AI path is used for the configured main interval only, with reuse of compatible technical evidence when available
