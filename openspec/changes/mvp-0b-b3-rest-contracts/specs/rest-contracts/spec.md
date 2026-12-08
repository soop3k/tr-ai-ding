# Spec Delta

## Purpose

Provides a stable, secure REST contract through which the MVP application and UI create, observe, recover, and diagnose jobs while exposing bounded health, links, documentation, and generated client representations.

## ADDED Requirements

### Requirement: Expose the canonical REST contract

The system SHALL expose the approved v1 health, CSRF, links, job, execution-history, retry, OpenAPI schema, and Swagger routes with JSON snake_case representations and no trailing-slash redirects.

#### Scenario: Contract routes are discoverable

- **WHEN** a client requests the documented route set
- **THEN** each route returns its documented representation and status, and the OpenAPI schema describes the same paths and fields

#### Scenario: Unknown job is safe

- **WHEN** a client requests an unknown job identifier
- **THEN** the API returns a no-store RFC 9457 Problem Details 404 without internal payload or stack trace

### Requirement: Protect REST mutations

The system SHALL require a same-origin CSRF-protected request for every REST mutation and reject a cross-origin mutation even when a token is supplied.

#### Scenario: Missing CSRF protection is rejected

- **WHEN** a client submits a mutation without a valid CSRF token
- **THEN** the API returns a no-store 403 Problem Details response and creates no job or retry command

#### Scenario: Cross-origin mutation is rejected

- **WHEN** a client submits a mutation with an untrusted Origin
- **THEN** the API returns a 403 Problem Details response and performs no state change

### Requirement: Return bounded health and safe errors

The system SHALL return bounded health component states and consistent Problem Details errors without exposing credentials, stack traces, or false-green dependency status.

#### Scenario: Dependency degradation is represented

- **WHEN** a bounded health probe reports a dependency failure or unknown state
- **THEN** the health endpoint returns 200 with DEGRADED or UNKNOWN component status while API readiness remains separately defined

#### Scenario: Validation errors are actionable

- **WHEN** a client sends invalid job input, pagination, or idempotency headers
- **THEN** the API returns a stable 4xx Problem Details response with safe field-level error information

### Requirement: Keep the generated client aligned

The system SHALL keep the generated TypeScript client and runtime REST/OpenAPI contract synchronized.

#### Scenario: Contract drift is detected

- **WHEN** the contract source and generated TypeScript representations diverge
- **THEN** the repository contract check fails with an actionable difference

#### Scenario: Client represents terminal and recovery states

- **WHEN** the UI consumes job, execution, health, or error responses
- **THEN** the generated types represent all approved states and nullable fields without unsafe fabricated success values
