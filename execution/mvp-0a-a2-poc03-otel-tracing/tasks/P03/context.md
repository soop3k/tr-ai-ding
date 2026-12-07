# Task context — P03 OpenTelemetry trace propagation proof

## Assignment

Implement the approved POC03 test-only compatibility proof for OpenTelemetry, Jaeger, Kafka, PostgreSQL, Outbox, and Inbox propagation. Do not implement production REST, worker, Flow, UI, Loki retention, or delayed retry.

## Base and ownership

- Base revision: `244a050b0843b00393b7c9bd88ebbbc7d96c360d`
- Allowed writes: `tests/poc03/**` only.
- Parent owns execution evidence, OpenSpec artifacts, and Git commits.
- Preserve existing user-owned untracked files.

## Acceptance criteria

- Real Kafka, PostgreSQL, and Jaeger-compatible OTLP path is exercised; fake-only tests are insufficient.
- W3C trace context and correlation identity survive durable Outbox/Kafka boundaries.
- Consumer and DB effect spans are linked and queryable by trace identity.
- Exporter/collector failure is bounded and non-fatal to effect/ACK correctness.
- Diagnostics redact credentials and arbitrary payload secrets.
- No delayed retry, `available_at`, DLQ, Redis, replacement queue, or production worker changes.

## Reporting

Report changed files, exact dependency/image digests, commands and outputs, trace query evidence, failure-mode evidence, limitations, and recommendation for dependent production work. Do not commit.
