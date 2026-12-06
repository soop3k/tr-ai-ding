# Proposal

## Why

MVP-0A needs an observable end-to-end execution path before production jobs and REST/UI work depend on it. POC03 will prove that a trace context survives the REST, durable Outbox, Kafka, consumer, and PostgreSQL boundaries, while telemetry failure remains non-fatal to the job.

## What Changes

- Add an isolated OpenTelemetry/Jaeger compatibility proof for REST-to-database trace propagation.
- Verify trace and correlation context is serialized with the Outbox/Kafka message and recovered by the consumer.
- Verify a consumer span links to database work and is queryable in Jaeger.
- Verify telemetry exporter/collector failure does not roll back or duplicate the application effect.
- Keep Loki log correlation and seven-day trace retention as 0B scope; do not add delayed retry, DLQ, Redis, or a replacement queue.

## Capabilities

### New Capabilities

- `otel-trace-propagation`: Durable propagation and non-fatal tracing across REST, Outbox, Kafka, consumer, and PostgreSQL boundaries.

### Modified Capabilities

- None.

## Impact

This is a test-first compatibility proof under `tests/poc03/**` using the existing isolated runtime and the accepted POC01/POC02 contracts. It may add pinned OpenTelemetry SDK/exporter test dependencies and a Jaeger test service or equivalent isolated probe, but it does not yet add production worker, REST, Flow, or UI code.
