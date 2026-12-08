# Spec Delta

## Purpose

This capability proves that application jobs execute through a deterministic
CrewAI Flow boundary with observable Python step evidence and no LLM dependency.

## ADDED Requirements

### Requirement: Jobs execute through a Python-only Flow

The system SHALL execute the approved MVP-0 diagnostic step through a CrewAI
Flow containing no LLM invocation or provider credential requirement.

#### Scenario: Deterministic checksum succeeds

- **WHEN** a valid diagnostic command reaches the worker handler
- **THEN** the handler awaits the Flow and the Flow returns the SHA-256 checksum of UTF-8 `traiding-mvp0` without a trailing newline

### Requirement: Flow results include durable step evidence

The system SHALL expose a structured result and execution evidence that identify
the completed Python step and its trace/correlation context.

#### Scenario: Successful step is persisted

- **WHEN** the Flow completes successfully
- **THEN** a short database unit of work persists the result, step evidence, and terminal success before the message is acknowledged

### Requirement: Flow failures are bounded and safe

The system SHALL classify controlled failures and timeouts without leaking
secrets or allowing an unbounded handler execution.

#### Scenario: Controlled failure is recorded

- **WHEN** a diagnostic command requests the approved simulated failure mode
- **THEN** the Flow returns a sanitized error outcome within the configured timeout and the database records no false success effect

### Requirement: Flow execution does not block message intake

The system SHALL keep the asynchronous message handler responsive while a Flow
step is running and SHALL preserve the existing commit-before-ACK boundary.

#### Scenario: Concurrent deliveries remain responsive

- **WHEN** one Flow execution is delayed within its timeout and another message is delivered
- **THEN** the second delivery can make progress without event-loop starvation, and each ACK follows its own committed unit of work
