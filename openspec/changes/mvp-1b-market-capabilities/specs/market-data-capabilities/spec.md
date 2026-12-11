# Spec Delta

## Purpose

Provides bounded, provenance-aware market-data access through two interchangeable providers while keeping unsupported capabilities and unavailable credentials explicit to users and downstream jobs.

## ADDED Requirements

### Requirement: Provider capability status is honest

The system SHALL expose each configured provider's availability, supported operations, intervals, venues, and observed limitations without representing unknown or unconfigured capability as available.

#### Scenario: Missing Twelve Data credential

- **WHEN** `TWELVE_DATA_API_KEY` is absent
- **THEN** Twelve Data appears as `NOT_CONFIGURED` and no request is sent to the provider

### Requirement: Search returns explicit instrument identity

The system SHALL provide bounded search by symbol or name with provider, venue, currency, instrument type, and capability metadata, requiring explicit selection before persistence.

#### Scenario: Search matches multiple venues

- **WHEN** a user searches a ticker that exists on more than one venue
- **THEN** the response returns separate bounded results and does not infer a venue from ticker alone

### Requirement: Quote and fundamentals preserve provenance

The system SHALL expose quote and basic fundamental data with source, as-of timestamp, currency or units, and nullable missing fields; unsupported values SHALL be represented as missing or not applicable.

#### Scenario: Provider lacks a fundamental field

- **WHEN** the selected provider does not return a requested fundamental
- **THEN** the response marks that field missing or not applicable and does not synthesize a value

### Requirement: Compatible fallback is explicit

The system SHALL use the configured primary provider and fall back only to a compatible provider after a transient, rate-limit, unavailable, unsupported, or incomplete-data failure, recording the provider actually used and the fallback reason.

#### Scenario: Yahoo import is unavailable

- **WHEN** Yahoo cannot satisfy a candle request and Twelve Data is configured with compatible capability
- **THEN** the job attempts Twelve Data once within its bounds and records the selected source and fallback reason

### Requirement: Provider requests are bounded and safe

The system SHALL enforce bounded result size, timeout, retry, and request parameters per provider, redact credentials, and return typed safe errors for unsupported, unavailable, rate-limited, malformed, or incomplete responses.

#### Scenario: Unsupported interval

- **WHEN** a request targets an interval absent from the provider capability matrix
- **THEN** the request fails with `UNSUPPORTED_CAPABILITY` without making a provider call
