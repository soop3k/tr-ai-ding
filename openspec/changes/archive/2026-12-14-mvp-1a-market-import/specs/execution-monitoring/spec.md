# Spec Delta

## Purpose

Provides a single execution view for Python-only market-import work that exposes durable progress, step history, traces, retries, and honest unavailable or failed states across the existing job API and UI modules.

## ADDED Requirements

### Requirement: Record the import flow graph

The system SHALL record each market-import Flow step as a durable Python execution step with status, attempt, timestamps, result reference, and trace correlation.

#### Scenario: Step completes

- **WHEN** a market-import worker completes a Python step
- **THEN** the job detail reports the step as completed with duration, result reference, and trace correlation without AI cost fields

#### Scenario: Step fails

- **WHEN** a Python step fails
- **THEN** the step reports a safe error and the job remains visibly failed, retrying, or recoverable according to its durable state

### Requirement: Observe and retry imports from the UI

The system SHALL provide real REST-backed UI views for source status, import submission, job progress, step details, history, and retry with loading, stale, empty, unavailable, and error states.

#### Scenario: Observe a running import

- **WHEN** a user submits an import from the source-data view
- **THEN** the UI displays the accepted job, polls its status, shows the Python step graph, and renders actual coverage when terminal

#### Scenario: Retry a failed import

- **WHEN** a user retries a failed import
- **THEN** the UI submits an idempotent retry, preserves the prior attempt history, and shows the new generation rather than fabricating completion

### Requirement: Keep execution telemetry safe

The system SHALL expose trace and error references without returning provider credentials, raw authorization values, or unbounded provider payloads.

#### Scenario: Safe execution detail

- **WHEN** a client reads an import job or step
- **THEN** sensitive configuration is absent and errors are bounded, typed, and actionable
