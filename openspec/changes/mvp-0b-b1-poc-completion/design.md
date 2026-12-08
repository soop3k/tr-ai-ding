# Design

## Context

The accepted 0A runtime already contains reusable jobs, messaging, Flow, and
telemetry seams. B1 must extend those seams and prove them against real
services, while the current checkout contains intentional POC04 harness
deletions that must remain untouched. See `proposal.md` and the diagnostic-job
spec delta for the required behavior.

## Goals / Non-Goals

**Goals:**

- Exercise recovery scenarios through the existing runtime modules and real
  PostgreSQL, Kafka, and observability services.
- Keep production behavior in approved backend modules; tests provide isolation
  and evidence rather than replacement implementations.
- Produce reproducible, exact-revision PoC reports and independent QG-1/QG-2
  review evidence.

**Non-Goals:**

- Do not restore or modify the intentionally deleted `tests/poc04/Dockerfile`
  or `tests/poc04/run.py`.
- Do not add DLQ, Redis, LLM providers, a replacement queue, public API shape
  changes, or B2–B6 functionality.
- Do not claim historical PoC reports as current-revision evidence.

## Decisions

- **Extend runtime seams, keep verification near real boundaries.** Existing
  outbox, consumer, Flow, and telemetry modules remain the system under test;
  disposable fixtures only provision services and failure timing. This avoids
  a test-only substitute for required runtime behavior.
- **Use deterministic fault injection at boundaries.** Simulate publisher,
  consumer, Flow, and exporter interruption with explicit test controls rather
  than arbitrary sleeps. This makes crash/restart, fencing, and telemetry
  isolation assertions reproducible.
- **Separate PoC evidence from application acceptance.** Each PoC report records
  lock/image versions, environment, commands, exit code, logs/traces, and
  limitations. B1 cannot advance until all four current-revision PoCs and the
  required independent reviews pass.
- **Treat observability retention as configuration plus runtime evidence.**
  Verify the configured storage/retention behavior through the actual service
  APIs and correlate logs by trace ID; configuration inspection alone is not a
  PASS.

## Risks / Trade-offs

- [Failure timing is nondeterministic] → use bounded barriers and explicit
  readiness checks; record any environment limitation rather than weakening the
  scenario.
- [Real Kafka rebalances are slow or flaky] → isolate the Compose project,
  create the required partitions, and assert durable state rather than timing
  alone.
- [Observability services consume substantial resources] → run only the
  required isolated profile and capture resource usage; do not alter the
  shared development stack.
- [Dirty workspace ownership is unclear] → preserve all current edits and use
  only disjoint new paths until ownership is explicitly reconciled.

## Migration Plan

No production migration is planned. Additive runtime/schema changes, if proven
necessary by the approved tasks, must include migrations and rollback-safe
tests. On failure, stop the dependent B1 lane and retain the exact evidence;
do not archive or advance to B2.

## Supersession note

This design records the former B1 plan for historical traceability. The current
approved MVP-0 acceptance model supersedes its aggregate QG-2 dependency and
extended PoC verification obligations. Do not execute those obsolete tasks;
reconcile acceptance through the current minimal PoC criteria and B6 integrated
application review.
