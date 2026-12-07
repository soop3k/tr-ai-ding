# transactional-outbox Specification

## Purpose

Provides durable, idempotent command publication semantics so a database state change and its pending broker message remain consistent across commit, rollback, acknowledgement, and restart failures.

## Requirements

### Requirement: Domain state and Outbox enqueue are atomic

The system SHALL commit the domain state change and its corresponding Outbox record in the same PostgreSQL transaction, or persist neither change.

#### Scenario: Successful transaction persists both records

- **WHEN** an application operation creates or updates domain state and enqueues a command before the transaction commits
- **THEN** the committed database contains both the domain change and exactly one Outbox record for that command

#### Scenario: Domain failure rolls back the Outbox record

- **WHEN** the application transaction fails before commit after preparing a domain change and an Outbox record
- **THEN** neither the domain change nor the Outbox record is visible after rollback

### Requirement: Publication state follows broker acknowledgement

The system SHALL mark an Outbox record as published only after the broker acknowledges the message, and SHALL retain an unacknowledged record for later retry.

#### Scenario: Broker acknowledgement permits publication marking

- **WHEN** the publisher sends an Outbox message and receives a successful broker acknowledgement
- **THEN** the record may be marked published with the acknowledgement outcome persisted

#### Scenario: Broker failure retains the pending message

- **WHEN** the broker rejects the message or the publisher cannot obtain an acknowledgement
- **THEN** the Outbox record remains unpublished and eligible for a bounded retry

#### Scenario: Crash after broker acknowledgement is safe

- **WHEN** the process crashes after broker acknowledgement but before the publication mark commits
- **THEN** restart may publish the message again, and downstream processing can identify the duplicate by its stable message identity

### Requirement: Message identity and delivery metadata are preserved

The system SHALL preserve the command message identity, broker key, payload, and supported headers from Outbox storage through publication without silently changing their values.

#### Scenario: Key and headers survive publication

- **WHEN** an Outbox record with a message key and trace or correlation headers is published
- **THEN** the broker receives the same key, payload identity, and header values

### Requirement: Unpublished records are immediately retryable

The system SHALL retain an unacknowledged Outbox record for bounded immediate re-publication and SHALL NOT require delayed retry scheduling or an `available_at` field in MVP-0.

#### Scenario: Pending retry is selected without delayed scheduling

- **WHEN** an unpublished message is revisited after a broker failure or process restart
- **THEN** the publisher may select it on a later bounded sweep without requiring an availability timestamp

#### Scenario: No replacement scheduler is introduced

- **WHEN** the approved outbox library has no delayed retry API
- **THEN** the system continues with immediate retry semantics and does not add a custom queue or scheduler
