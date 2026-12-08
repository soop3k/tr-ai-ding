# Spec Delta

## Purpose

Provides bounded operational maintenance for durable application jobs so expired work can be recovered safely and old terminal records can be removed without harming pending work, replay protection, or retry correctness.

## ADDED Requirements

### Requirement: Recover expired leases safely

The system SHALL periodically identify expired active attempts and transition them to INTERRUPTED using generation and lease fencing.

#### Scenario: Expired attempt is interrupted

- **WHEN** an active attempt has passed its lease deadline without a valid heartbeat
- **THEN** maintenance records the interruption, releases the job for explicit recovery, and prevents the expired worker from resuming it

#### Scenario: Live attempt is preserved

- **WHEN** an active attempt has a current heartbeat and unexpired lease
- **THEN** maintenance leaves the attempt and its job unchanged

### Requirement: Retain terminal technical jobs safely

The system SHALL delete only terminal technical jobs older than the configured retention period after their related messaging work is resolved.

#### Scenario: Old terminal job is removed

- **WHEN** a terminal technical job is older than the configured retention period and has no unresolved outbox dependency
- **THEN** maintenance removes the job and dependent execution history

#### Scenario: Pending or unresolved work is retained

- **WHEN** a job is pending, active, interrupted-awaiting-retry, or related to unresolved messaging work
- **THEN** maintenance does not delete the job or the records required for safe recovery and deduplication
