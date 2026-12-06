# Design

## Context

POC01 already proves the PostgreSQL transaction and Outbox boundary. The A1
Compose substrate provides the real Kafka and PostgreSQL services, while the
application currently has no consumer-side implementation. This PoC is a
test-only vertical slice; it must not become the production worker or introduce
an alternative queue.

## Goals / Non-Goals

**Goals:**

- Exercise the real FastStream Kafka consumer path with AsyncIO.
- Use a project-owned adapter for PostgreSQL Inbox state and deterministic probe
  effects, while testing the approved library/transport contracts directly.
- Make commit-before-ACK, deduplication, restart/rebalance, timeout/retry, and
  invalid-message disposition observable and reproducible.

**Non-Goals:**

- No production jobs/worker package, CrewAI Flow, REST endpoint, UI, DLQ,
  Celery, Redis, or delayed retry scheduler.
- No weakening of the canonical envelope or arbitrary job-id trust.

## Decisions

- **Real Kafka/FastStream path:** use the A1 Kafka container and FastStream
  subscriber/publisher APIs. A fake broker may support unit probes, but cannot
  substitute for the integration acceptance path.
- **Inbox identity:** enforce `UNIQUE(message_id, consumer_name)` in the
  project-owned PostgreSQL probe schema. Terminal outcomes are immutable; a
  duplicate delivery is a durable no-op.
- **Transaction boundary:** perform validation, Inbox/effect writes, and final
  outcome in Django `transaction.atomic`; emit ACK only from the post-commit
  path. A broker await must never occur inside the DB transaction.
- **Recovery model:** model restart/rebalance as deterministic redelivery and
  bounded immediate retry. Do not add `available_at`, a scheduler, a DLQ, or a
  replacement queue.
- **Invalid input:** persist only sanitized disposition metadata and never use an
  untrusted payload `job_id` to create or mutate a job.

## Risks / Trade-offs

- [Kafka timing makes tests flaky] → use isolated topics/groups, deterministic
  probe messages, bounded timeouts, and explicit readiness checks.
- [Async Django access leaks across transaction boundaries] → keep DB work in
  synchronous transaction helpers and assert no broker await occurs in atomic.
- [A real Kafka test consumes resources] → run it as a bounded POC02 target on
  the existing Compose substrate and clean topics/groups after each run.
- [Production retry semantics remain incomplete] → record the release control
  as A3 work; POC02 proves only bounded probe behavior.

## Migration Plan

No production migration is introduced. On PASS, carry the Inbox and ACK
contract into the P3/P4 implementation plan. On FAIL, stop dependent worker
implementation and preserve the report and broker/database evidence.

## Open Questions

None; the required transport, transaction, deduplication, and retry boundaries
are fixed by the approved MVP-0 specifications.
