# market-data-import Specification

## Purpose

Provides a real, bounded market-data import path that lets the user register an instrument, verify its source, import historical OHLCV candles, and inspect persisted data with honest provenance and failure states.

## Requirements

### Requirement: Register and inspect an instrument

The system SHALL allow a user to register one provider-backed instrument only after validating its provider symbol and venue identity.

#### Scenario: Register supported instrument

- **WHEN** a client submits a valid provider, symbol, exchange, type, and name
- **THEN** the system validates the provider identity and returns the canonical instrument without creating a duplicate for the same venue and symbol

#### Scenario: Reject unknown identity

- **WHEN** provider identity validation cannot confirm the submitted instrument
- **THEN** the system returns a typed provider or validation error and does not persist the instrument

### Requirement: Report configured source status

The system SHALL expose configured market sources without returning credentials and SHALL provide an asynchronous source connection test.

#### Scenario: Source test succeeds

- **WHEN** the user starts a test for a configured source
- **THEN** the API accepts a source-test job and the completed result reports provider, latency, capabilities, and checked time without secrets

#### Scenario: Source unavailable

- **WHEN** the source cannot be reached or returns a bounded provider error
- **THEN** the source-test job completes as failed with a safe typed error and the UI does not show the source as healthy

### Requirement: Import and persist OHLCV candles

The system SHALL accept a manual import for a registered instrument and supported interval, fetch real provider data, normalize valid OHLCV records, and persist them with source, fetch time, price basis, closed state, and quality metadata.

#### Scenario: Successful manual import

- **WHEN** the user submits a valid instrument, interval, and bounded historical range
- **THEN** the API returns HTTP 202 with a job identifier and the completed job reports actual coverage and inserted or updated candle counts

#### Scenario: Insufficient or malformed provider data

- **WHEN** the provider returns no usable records, invalid OHLCV values, or an unsupported interval
- **THEN** the import fails with a typed error, records the issue, and never fabricates candles or a successful result

### Requirement: Make imports idempotent and recoverable

The system SHALL deduplicate repeated import intent and candle effects, preserve provenance, and retry only recoverable failures within the configured attempt policy.

#### Scenario: Repeated import

- **WHEN** the same import request is submitted with the same idempotency key or the same active canonical intent
- **THEN** the system returns the existing job or reuses its durable effect without duplicate candles

#### Scenario: Recoverable failure

- **WHEN** a provider timeout or rate-limit failure occurs before the retry limit
- **THEN** the job records the failed attempt, schedules a fenced retry, and retains the final safe error if recovery is exhausted

### Requirement: Expose imported candles and coverage

The system SHALL provide bounded REST reads for an instrument's candles and the import's requested and actual coverage, source, quality, and issues.

#### Scenario: Read imported data

- **WHEN** a client requests a bounded interval and date range for a registered instrument
- **THEN** the API returns persisted candles in UTC order with provenance and pagination metadata

#### Scenario: No imported data

- **WHEN** the requested range has no persisted candles
- **THEN** the API returns an explicit empty or unavailable result and never returns placeholder prices
