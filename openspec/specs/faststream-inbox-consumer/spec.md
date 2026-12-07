# faststream-inbox-consumer Specification

## Purpose

This capability defines the durable consumer boundary between Kafka messages and
PostgreSQL application effects, so later workers can process at-least-once
delivery without duplicating effects or acknowledging work before commit.

## Requirements

### Requirement: Consumer processing is transactionally deduplicated

The system SHALL identify a consumer delivery by `message_id` and stable
`consumer_name`, and SHALL commit the Inbox record and application effect in one database transaction.

#### Scenario: First delivery commits one effect

- **WHEN** a valid command is delivered for the first time to a consumer
- **THEN** the consumer writes one Inbox outcome and one application effect in the same committed transaction

#### Scenario: Duplicate delivery is a no-op

- **WHEN** the same `message_id` is delivered again to the same `consumer_name` after a terminal Inbox outcome exists
- **THEN** the consumer performs no second application effect and acknowledges the duplicate safely

### Requirement: Acknowledgement follows durable commit

The system SHALL acknowledge a Kafka delivery only after the Inbox outcome and its application effect have committed successfully.

#### Scenario: Database rollback does not acknowledge

- **WHEN** processing fails before the Inbox transaction commits
- **THEN** the delivery remains unacknowledged and its database effect is absent

#### Scenario: Commit precedes acknowledgement

- **WHEN** processing succeeds
- **THEN** observers can verify the committed Inbox/effect before the broker ACK is emitted

### Requirement: Delivery recovery is bounded and generation-safe

The system SHALL recover from duplicate delivery, consumer restart, partition rebalance, and bounded transient retry without applying a stale generation or executing an application effect more than once.

#### Scenario: Restart reprocesses an uncommitted delivery

- **WHEN** the consumer stops before committing Inbox and the message is delivered after restart
- **THEN** the restarted consumer can process it and commit exactly one effect

#### Scenario: Stale generation is ignored

- **WHEN** a delivery refers to a terminal job or an older generation
- **THEN** the consumer records an ignored/no-op Inbox outcome and does not write a current-generation effect

#### Scenario: Transient failure remains bounded

- **WHEN** processing encounters a configured transient timeout or broker delivery failure
- **THEN** the delivery remains eligible for a later bounded immediate attempt without `available_at`, delayed scheduling, a DLQ, or a replacement queue

### Requirement: Invalid messages fail safely

The system SHALL reject invalid envelopes without trusting arbitrary payload identifiers, leaking secrets, or creating an application effect.

#### Scenario: Invalid envelope is safely acknowledged after durable disposition

- **WHEN** a message has invalid JSON or fails strict envelope validation
- **THEN** the consumer records a sanitized disposition with topic/partition/offset context, creates no job effect, and acknowledges only after that disposition is durable
