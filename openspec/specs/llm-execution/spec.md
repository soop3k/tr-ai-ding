# llm-execution Specification

## Purpose

Route model calls through a common execution boundary that enforces global spending limits and preserves attributable, sanitized usage.

## Requirements

### Requirement: Enforce bounded, allowlisted routing

Each model attempt SHALL use the run's versioned effective configuration with an allowed route and bounded parameters. Configured fallback SHALL be bounded and used only on eligible failure, never after cancellation or budget denial. Disabled, unconfigured or unpriced routes SHALL not dispatch.

#### Scenario: An eligible fallback is available

- **WHEN** an eligible attempt fails and the next configured route is enabled, priced and within both limits
- **THEN** the fallback is reserved and recorded as a separate attempt before dispatch

### Requirement: Reserve both global budgets before dispatch

Each actual call SHALL reserve conservatively against both global USD daily and monthly limits atomically before dispatch. Settlement SHALL use actual usage when known, release only known unspent amounts, and retain unresolved charges conservatively. Python-only jobs SHALL remain available when AI spending is denied.

#### Scenario: Reservations compete for remaining budget

- **WHEN** workers concurrently request more aggregate capacity than either remaining limit allows
- **THEN** excess reservations are denied without making a provider call

#### Scenario: Charge is uncertain

- **WHEN** an attempt times out or is interrupted and its billable outcome is unknown
- **THEN** its held capacity remains accounted for and is not reported as zero cost

### Requirement: Store and expose sanitized usage per attempt

The system SHALL correlate each model attempt with its run, job, step and trace, and record its actual model, outcome, duration, available tokens and cost, uncertainty and pricing version. It SHALL not store or expose credentials or private reasoning; retained payloads SHALL be sanitized and separately expirable.

#### Scenario: Usage differs from estimate or is unavailable

- **WHEN** the provider returns usage different from the reservation, or does not provide usage
- **THEN** budget and attempt views show settled known usage or explicit uncertainty, without exposing raw vendor errors or secrets
