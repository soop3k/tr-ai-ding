# Spec Delta

## ADDED Requirements

### Requirement: Preserve complete attempt and step history

The system SHALL preserve every execution attempt and each Flow step outcome for a job, including terminal status, bounded error information, duration, heartbeat data, generation, and trace correlation.

#### Scenario: History includes recovery attempts

- **WHEN** a job fails and is later retried
- **THEN** the status and history representations retain both the failed attempt and the later attempt in execution order without overwriting either result

#### Scenario: Step history is safe

- **WHEN** a client requests execution history
- **THEN** the response contains sanitized result/error fields and excludes credentials, raw payload secrets, and internal stack traces

### Requirement: Support fenced manual recovery

The system SHALL allow a failed or interrupted diagnostic job to be retried through a new generation while preventing stale attempts from changing the current job or producing duplicate terminal effects.

#### Scenario: Manual retry creates a new generation

- **WHEN** a client retries a FAILED or INTERRUPTED job with an idempotency key
- **THEN** the API accepts one retry generation and publishes one corresponding command, while repeating the same idempotency key returns the same accepted retry

#### Scenario: Stale attempt is fenced

- **WHEN** an earlier attempt finishes after a newer retry generation has been claimed
- **THEN** the earlier attempt cannot update the current job, step result, or terminal status

### Requirement: Bound terminal recovery behavior

The system SHALL classify recoverable failures, timeouts, and exhausted retries into stable terminal states without acknowledging work before durable state is committed.

#### Scenario: Retry limit is exhausted

- **WHEN** all configured attempts for a recoverable diagnostic failure are consumed
- **THEN** the job becomes FAILED, every attempt remains queryable, and no further automatic retry is created

#### Scenario: Timeout becomes interrupted work

- **WHEN** an active attempt exceeds its lease or Flow deadline
- **THEN** maintenance marks the attempt and job INTERRUPTED with a safe error summary, making it eligible for explicit manual retry
