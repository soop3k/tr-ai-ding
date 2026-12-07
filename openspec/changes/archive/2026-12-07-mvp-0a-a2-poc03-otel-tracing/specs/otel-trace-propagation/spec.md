# Spec Delta

## Purpose

This capability proves that execution context remains correlated across the durable message path, so operators can inspect one job from REST ingress through Kafka consumption and database effect without making telemetry a correctness dependency.

## ADDED Requirements

### Requirement: Trace context crosses durable message boundaries

The system SHALL preserve valid W3C trace context and correlation identity when a REST-originated command is stored in the Outbox and propagated through Kafka to the consumer.

#### Scenario: REST context reaches the consumer

- **WHEN** a command with trace and correlation context is enqueued and published
- **THEN** the consumer extracts the same context from message headers and creates a linked consumer span

### Requirement: Consumer and database work are observable together

The system SHALL record a consumer span that is linked to the durable database effect and is queryable in the isolated Jaeger test backend.

#### Scenario: Jaeger contains the execution trace

- **WHEN** the consumer commits the Inbox/effect transaction
- **THEN** the trace backend contains the ingress, publish, consume, and database spans with the same trace identity

### Requirement: Telemetry failure is non-fatal

The system SHALL keep application correctness independent of exporter or collector availability.

#### Scenario: Exporter outage does not lose the effect

- **WHEN** telemetry export fails or the collector is unavailable during processing
- **THEN** the command still has the expected durable effect and ACK/transaction semantics remain unchanged

### Requirement: Trace identifiers are safe in diagnostics

The system SHALL correlate logs and diagnostics by trace identity without exposing credentials or arbitrary payload secrets.

#### Scenario: Diagnostic correlation is sanitized

- **WHEN** a trace-correlated diagnostic is emitted
- **THEN** it contains the trace/correlation identifiers and redacts credentials and sensitive payload fields
