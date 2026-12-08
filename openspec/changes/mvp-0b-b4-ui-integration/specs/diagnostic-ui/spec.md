# Spec Delta

## Purpose

Provides a real browser workflow for submitting and observing diagnostic jobs through the public REST boundary, giving MVP-0 users actionable status, result, retry, and failure feedback without fabricated data.

## ADDED Requirements

### Requirement: Provide a real diagnostic job screen

The system SHALL provide a compact dark diagnostic screen that uses the public REST API and never substitutes mock job data for an API response.

#### Scenario: Submit a diagnostic job

- **WHEN** a user submits the diagnostic action with valid input
- **THEN** the browser sends the request through the application proxy and shows the accepted job identifier and loading state

#### Scenario: Reject invalid input

- **WHEN** the user submits missing or invalid diagnostic input
- **THEN** the screen shows the API's safe actionable error and does not show a fabricated job or result

### Requirement: Poll and display diagnostic progress

The system SHALL poll an accepted job through REST and display current status, progress, attempt information, and durable step history.

#### Scenario: Job completes

- **WHEN** polling receives a COMPLETED job response
- **THEN** the screen shows the terminal result, checksum, trace link when provided, and recorded execution history

#### Scenario: Job is still running

- **WHEN** polling receives a non-terminal job response
- **THEN** the screen shows the current state and progress and continues polling with bounded adaptive timing

### Requirement: Handle stale and unavailable data

The system SHALL distinguish loading, stale, failed, and unavailable-backend states and provide an actionable recovery path.

#### Scenario: Polling fails after data was shown

- **WHEN** a status request fails after the screen has displayed job data
- **THEN** the screen marks the displayed data stale, preserves the last known data, and offers retry without claiming a fresh terminal result

#### Scenario: Backend is unavailable initially

- **WHEN** the create or first status request cannot reach the backend
- **THEN** the screen shows an actionable unavailable state and no success data

### Requirement: Provide bounded application navigation

The system SHALL provide the approved application shell and clearly label unavailable future screens without exposing fake domain content.

#### Scenario: Open a future placeholder

- **WHEN** a user selects a not-yet-implemented navigation item
- **THEN** the shell shows a disabled or placeholder state labeled with its delivery stage and keeps the diagnostic workflow available
