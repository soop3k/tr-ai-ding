# diagnostic-job Specification

## Purpose

Provides a durable, observable diagnostic job that proves the platform can move a user request through the real HTTP, persistence, messaging, worker, orchestration, and UI boundaries.

## Requirements

### Requirement: Create a diagnostic job

The system SHALL accept a diagnostic-job request through the REST API and return HTTP 202 with a stable job identifier without executing the job inline.

#### Scenario: Accepted diagnostic request

- **WHEN** a client sends a valid diagnostic request through the public REST route
- **THEN** the API returns HTTP 202 and a job identifier, and the job is durably recorded for asynchronous execution

#### Scenario: Invalid diagnostic request

- **WHEN** a client sends a malformed or missing diagnostic input
- **THEN** the API returns a Problem Details response with a 4xx status and does not enqueue a job

### Requirement: Execute a diagnostic job through the platform path

The system SHALL execute each accepted diagnostic job through a transactional outbox, Kafka/FastStream consumer, and Python-only CrewAI Flow with no LLM dependency.

#### Scenario: Successful execution

- **WHEN** a worker receives an accepted diagnostic command
- **THEN** it claims one fenced attempt, runs the Flow's deterministic SHA-256 step, stores the result, and marks the job COMPLETED

#### Scenario: Retry after a recoverable failure

- **WHEN** an attempt fails with a recoverable worker error before its retry limit
- **THEN** the system records the failed attempt and schedules a new fenced attempt without producing duplicate terminal results

#### Scenario: Terminal failure

- **WHEN** all configured attempts fail or the failure is non-recoverable
- **THEN** the system marks the job FAILED with a safe error summary and preserves every attempt

### Requirement: Preserve atomic publication and inbox deduplication

The system SHALL commit job state and its outbox record atomically, publish only committed outbox records, and acknowledge an inbound message only after the inbox and business result transaction commits.

#### Scenario: Rollback does not publish

- **WHEN** the transaction creating a job is rolled back
- **THEN** no corresponding outbox record is visible to the publisher or Kafka

#### Scenario: Duplicate delivery is harmless

- **WHEN** the same message identifier is delivered more than once
- **THEN** the consumer performs the business effect at most once and acknowledges the duplicate after detecting the committed inbox record

### Requirement: Expose status and result by polling

The system SHALL provide REST status and result representations that expose the job identifier, current state, attempt history summary, deterministic result when complete, and safe error information when failed.

#### Scenario: Poll until complete

- **WHEN** a client polls an accepted job after the worker completes it
- **THEN** the API returns COMPLETED and the SHA-256 result associated with that job

#### Scenario: Poll an unknown job

- **WHEN** a client requests a job identifier that does not exist
- **THEN** the API returns a Problem Details 404 response

### Requirement: Correlate diagnostic execution in traces

The system SHALL propagate a trace correlation identifier across REST handling, outbox publication, Kafka consumption, worker execution, and the CrewAI Flow, while excluding secrets and raw credentials from telemetry.

#### Scenario: End-to-end trace correlation

- **WHEN** a diagnostic job completes through the real worker path
- **THEN** the resulting trace contains correlated spans for the HTTP request, message boundary, worker, and Flow step

#### Scenario: Safe telemetry

- **WHEN** application telemetry is emitted for a diagnostic request
- **THEN** credentials and secret configuration values are absent from span attributes and logs

### Requirement: Provide a minimal diagnostic UI

The system SHALL provide a dark, compact React diagnostic screen that invokes the REST API, shows loading/stale/error states, polls accepted jobs, and renders the final result without mock data.

#### Scenario: Create and observe from the browser

- **WHEN** a user submits the diagnostic action in the browser
- **THEN** the UI creates a real job through the proxied REST API and updates to the returned terminal result by polling

#### Scenario: Backend unavailable

- **WHEN** the API request or a polling request fails
- **THEN** the UI shows an actionable error state and does not display fabricated success data
