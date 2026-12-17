# instrument-watchlist Specification

## Purpose

Provides a durable analyst workspace for finding uniquely identified instruments and manually managing an unlimited watchlist without triggering automated market-data or analysis work.

## Requirements

### Requirement: Search the local instrument catalog

The system SHALL provide bounded, paginated local instrument search by ticker, name, exchange, currency, and type, returning canonical UUID identity and available source metadata.

#### Scenario: Search registered instruments
- **WHEN** a client submits a bounded local query
- **THEN** the response is newest-independent, stably ordered, paginated, and contains only registered instruments with explicit venue, currency, type, and provider mappings

#### Scenario: Empty catalog
- **WHEN** no registered instrument matches
- **THEN** the response is an explicit empty page and no provider request is made

### Requirement: Maintain a manual watchlist

The system SHALL allow a user to add, list, update monitoring mode, and remove uniquely identified instruments from a persistent watchlist without a count limit.

#### Scenario: Add an instrument
- **WHEN** a valid instrument UUID is added with an optional monitoring mode
- **THEN** one durable entry is returned with default mode FULL and no import, technical, AI, or provider job is created

#### Scenario: Add a duplicate
- **WHEN** the same instrument is added again
- **THEN** the API returns the existing entry idempotently or a typed conflict and never creates a second entry

#### Scenario: Remove an entry
- **WHEN** a watchlist entry is deleted
- **THEN** only the entry is removed; its instrument, candles, snapshots, runs, and history remain available

### Requirement: Expose watchlist read-side data honestly

The system SHALL return persisted latest price, comparable change, RSI, RVOL, freshness, and latest analysis metadata when available, with interval, timestamp, provenance, and explicit unavailable values.

#### Scenario: Read a watchlist
- **WHEN** the watchlist is requested
- **THEN** it is served from bounded database queries without N+1 provider calls, fabricated prices, or automatic LLM calls

#### Scenario: Missing read-side evidence
- **WHEN** a field has no comparable persisted evidence
- **THEN** the field is null or unavailable with a reason and is not represented as zero or a trading recommendation
