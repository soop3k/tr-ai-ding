# POC03 implementation plan — OpenTelemetry trace propagation proof

## Planning metadata

- Change: `mvp-0a-a2-poc03-otel-tracing`
- Base revision: `244a050b0843b00393b7c9bd88ebbbc7d96c360d`
- G1 artifacts: proposal/spec/design/tasks from the approved change at the base revision.
- Implementation scope: `tests/poc03/**`, this execution directory, and no production/shared infrastructure paths.
- Required runtime: Python 3.12, real Kafka/PostgreSQL, and isolated Jaeger-compatible OTLP endpoint.

## Ownership and lanes

| Lane | Owner | Exclusive writes | Dependencies |
|---|---|---|---|
| P03 implementation | `python_expert` | `tests/poc03/**` | POC01 Outbox and POC02 Inbox contracts |
| P03 test review | `test_generator` | advisory/result notes only | approved POC03 scenarios |
| Parent integration/evidence | parent | execution records, OpenSpec task checkboxes, Git | worker result and QG-1 |
| Final review | `code_reviewer`, `security_auditor`, `e2e_tester` | read-only | exact integrated revision |

No parallel writer may edit production modules, Compose/shared dependencies, or canonical specs.

## Task DAG

1. **Harness and API contract** — pin OpenTelemetry SDK/exporter and Jaeger image digests, verify W3C propagation APIs, endpoint readiness, bounded exporter failure, and redacted diagnostics.
2. **Durable propagation** — exercise ingress context through the POC01 Outbox seam and Kafka headers into a POC02 FastStream consumer; verify stable trace/correlation identity.
3. **Trace/effect linkage** — emit consumer and database spans, query real Jaeger by trace ID, and verify linked spans without holding a DB transaction across network awaits.
4. **Failure and evidence** — stop/fail telemetry export, prove effect/ACK correctness remains unchanged, run all checks, write exact result evidence, and complete independent code/security/E2E review.

## Required scenarios

- valid W3C context survives Outbox serialization, Kafka propagation, and consumer extraction;
- consumer and PostgreSQL effect spans are queryable in Jaeger under one trace identity;
- missing/malformed trace headers are handled safely without trusting payloads;
- exporter or collector outage does not roll back, duplicate, or block the application effect beyond bounded timeout;
- diagnostics include trace/correlation identifiers but redact credentials and arbitrary payload secrets;
- all generated topics/groups/schemas/Jaeger resources are isolated and cleaned up.

## Verification commands

```bash
sg docker -c 'PYTHONDONTWRITEBYTECODE=1 python3 tests/poc03/run.py'
python -m compileall -q tests/poc03
ruff check tests/poc03
openspec validate mvp-0a-a2-poc03-otel-tracing --type change --strict --no-interactive
git diff --check
```

Docker-backed Kafka/PostgreSQL/Jaeger verification is mandatory. If Jaeger or an OTLP-compatible endpoint cannot be pinned and queried, stop POC03 with BLOCKED/FAIL evidence rather than substituting fake-only acceptance.

## Stop conditions

- Do not add production REST, worker, Flow, UI, Loki retention, delayed retry, DLQ, Redis, or replacement queue code.
- Do not make telemetry export a prerequisite for database commit or broker ACK.
- Stop and request a spec update if the approved POC01/POC02 context cannot be propagated without changing their contracts.

## QG-1/QG-2

QG-1 requires owned-path diff, dependency/image provenance, all applicable tests, trace evidence, strict OpenSpec validation, and exact result report. QG-2 additionally requires exact-revision integrated testing plus independent code, security, and trace/E2E review. Archive only after QG-2 PASS.
