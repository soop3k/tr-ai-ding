# Design

## Context

POC01 establishes the transactional Outbox seam and POC02 establishes the FastStream Inbox/ACK boundary. This change is a test-only proof for the minimum 0A trace path; the existing Compose runtime remains the isolation boundary and full Loki/retention work remains 0B.

## Goals / Non-Goals

**Goals:**

- Exercise W3C propagation through durable headers and consumer extraction.
- Correlate ingress, publication, consumption, and PostgreSQL effect spans in Jaeger.
- Demonstrate telemetry outage tolerance and sanitized diagnostics.

**Non-Goals:**

- Production instrumentation, REST endpoints, worker/Flow implementation, or UI.
- Loki deployment, seven-day retention enforcement, delayed retry, DLQ, or replacement queues.

## Decisions

- Use OpenTelemetry SDK/manual instrumentation in the isolated probe so the test observes the exact header and span seam without coupling production modules prematurely. Automatic framework instrumentation is deferred because it would hide the durable propagation contract.
- Use W3C Trace Context headers and the existing correlation header as the canonical transport values; do not invent a second message identity.
- Export spans to an isolated Jaeger-compatible OTLP endpoint and query by trace identity. An in-memory exporter may be used for deterministic unit checks, but real Jaeger evidence is required for acceptance.
- Configure exporter errors to be recorded and bounded without raising into the transaction/ACK path. A failing collector must be tested separately from an application failure.

## Risks / Trade-offs

- [Risk] Collector startup or OTLP compatibility differs across images → pin image/dependency digests and run a real smoke probe before interpreting trace assertions.
- [Risk] Exporter retries could block the event loop → use bounded export timeouts and assert the application path completes while telemetry is unavailable.
- [Risk] Trace headers could leak secrets → allow only W3C trace/correlation fields and reuse the existing redaction checks.

## Migration Plan

No production migration. Keep all POC03 services and dependencies isolated to the test runner; remove only generated test resources during teardown.
