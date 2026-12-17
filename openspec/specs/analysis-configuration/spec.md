# analysis-configuration Specification

## Purpose

Provides validated, persistent analysis configuration for the two-series terminal while keeping settings non-secret, user-scoped, and independent from immutable historical runs.

## Requirements

### Requirement: Offer approved analysis presets

The system SHALL expose editable Intraday and Swing presets with the approved intervals, history ranges, indicator defaults, and explicit capability limits.

#### Scenario: Select Intraday
- **WHEN** the configuration screen selects Intraday
- **THEN** the main series defaults to 5m/30 days and confirmation to 1h/60 days with the supported MVP-1 indicators

#### Scenario: Select Swing
- **WHEN** the configuration screen selects Swing
- **THEN** the main series defaults to 1h/60 days and confirmation to 1D/1 year with the supported MVP-1 indicators

### Requirement: Validate and persist preferences

The system SHALL validate intervals, ranges, indicator parameters, modes, and layer allowlists before saving non-secret preferences, and SHALL support save and discard without starting work.

#### Scenario: Save valid preferences
- **WHEN** a user saves valid analysis and UI preferences
- **THEN** they are durable and reused by the configuration and terminal screens after restart

#### Scenario: Reject invalid or secret settings
- **WHEN** a request contains an unsupported parameter, secret, model limit, or future-stage feature
- **THEN** the API returns bounded validation errors, preserves the prior settings, and creates no job

### Requirement: Keep runs immutable across preference changes

Changing preferences SHALL never alter an existing run, snapshot, result, budget, or effective configuration.

#### Scenario: Change a default after a run
- **WHEN** a saved default or layer visibility is changed after an analysis completes
- **THEN** the old analysis reopens byte-for-byte with its original configuration and values
