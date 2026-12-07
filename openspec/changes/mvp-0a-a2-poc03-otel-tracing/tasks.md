# Tasks

## 1. Harness and dependency compatibility

- [x] 1.1 Add a pinned OpenTelemetry/Jaeger check image or isolated service harness and verify Python/SDK/exporter/Jaeger versions with real connectivity.
- [x] 1.2 Add W3C propagation and diagnostic-redaction contract tests, including malformed/missing context and exporter-unavailable behavior.

## 2. End-to-end trace proof

- [x] 2.1 Exercise REST-originated context through Outbox and Kafka headers into a real FastStream consumer, verifying trace/correlation identity preservation.
- [x] 2.2 Record consumer and PostgreSQL effect spans, query the real Jaeger backend, and verify one trace contains the expected linked spans.
- [x] 2.3 Prove telemetry outage does not change Inbox/Outbox transaction, effect, or ACK results; verify no secrets appear in diagnostics.

## 3. Evidence and gates

- [x] 3.1 Run the complete POC03 suite against real Kafka, PostgreSQL, and Jaeger with compile/lint/dependency checks and strict OpenSpec validation.
- [x] 3.2 Write the exact-revision result report with image/dependency provenance, trace evidence, commands, limitations, and 0B deferrals.
- [ ] 3.3 Complete independent code, security, and trace/E2E review; record QG-1/QG-2 PASS before any dependent production package.

## Workflow follow-up

- Obtain explicit G1 approval of the proposal/specification before implementation.
- Obtain separate G2 approval of the detailed implementation plan before writing code.
- Archive only after QG-2 PASS at the exact integrated revision.
