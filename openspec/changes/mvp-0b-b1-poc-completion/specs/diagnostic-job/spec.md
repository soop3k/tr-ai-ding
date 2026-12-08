# Spec Delta

## ADDED Requirements

### Requirement: Recover durable messaging after interruption

The system SHALL recover committed outbox and inbox state after broker, consumer, or process interruption without losing messages or applying a business effect twice.

#### Scenario: Republish after publisher interruption
- **WHEN** a publisher stops after Kafka acknowledgement but before recording publication state
- **THEN** restart reconciliation republishes or safely deduplicates the committed outbox record and preserves its headers and key

#### Scenario: Consumer restart after commit
- **WHEN** a consumer restarts after committing inbox and business state
- **THEN** redelivery is acknowledged as a duplicate without repeating the business effect

### Requirement: Handle concurrent partitions and rebalance safely

The system SHALL process concurrent Kafka deliveries without blocking the event loop and preserve transaction and acknowledgement boundaries across rebalance.

#### Scenario: Concurrent partition delivery
- **WHEN** multiple partitions deliver independent diagnostic commands concurrently
- **THEN** each command retains its own durable result and acknowledgement boundary while the event loop remains responsive

#### Scenario: Rebalance during delivery
- **WHEN** ownership of a partition changes while a command is being processed
- **THEN** only the fenced current attempt can commit the result and stale delivery work cannot create a duplicate effect

### Requirement: Support fenced recovery and durable step history

The system SHALL record every diagnostic attempt and Python step outcome durably, and manual recovery SHALL use fencing so an interrupted attempt cannot later overwrite a newer attempt.

#### Scenario: Manual recovery after lease expiry
- **WHEN** an operator retries a job whose previous attempt lease expired
- **THEN** a new fenced attempt is recorded, the old attempt is terminally interrupted, and only the new attempt may commit the result

#### Scenario: Flow retry preserves step history
- **WHEN** a Flow step fails and a later retry succeeds
- **THEN** the job retains the failed and successful step records with safe error details and exactly one terminal business result

#### Scenario: Stale attempt resumes late
- **WHEN** an interrupted attempt returns after a newer attempt has committed
- **THEN** the late attempt is rejected by fencing and cannot change job state, result, or step history

### Requirement: Isolate telemetry failures and retain correlated evidence

The system SHALL correlate REST, messaging, worker, and Flow telemetry in durable observability services while telemetry failure cannot change job correctness.

#### Scenario: Telemetry exporter unavailable
- **WHEN** trace or log export is unavailable during a diagnostic execution
- **THEN** the job still commits or fails according to its business transaction and the worker acknowledgement rule

#### Scenario: Correlated logs and traces retained
- **WHEN** a completed diagnostic job is inspected within the configured retention horizon
- **THEN** its trace identifier links the REST, broker, worker, Flow, and log records without exposing secrets
