# Design

## Context

The repository has a working PostgreSQL/Kafka runtime substrate but no application persistence model or verified Outbox adapter. The approved MVP-0 contracts require Django transaction boundaries, PostgreSQL durability, at-least-once publication, stable message metadata, and no transaction spanning network awaits. See `proposal.md`, `specification/mvp-0/POC.md`, `DATABASE.md`, and `KAFKA_EVENTS.md`.

## Goals / Non-Goals

**Goals:**

- Prove the approved `python-outbox-core` storage and publisher contracts against Django and PostgreSQL.
- Exercise commit/rollback, acknowledgement ordering, duplicate-after-crash, metadata preservation, and immediate retry behavior with deterministic tests.
- Define the smallest future-facing Unit of Work and Outbox port boundary without coupling application services to library internals.
- Produce a reproducible report with exact dependency versions, commands, results, logs, and limitations.

**Non-Goals:**

- No production Job Registry, REST endpoint, FastStream consumer, Inbox, CrewAI Flow, UI, or Jaeger service.
- No custom queue, retry topic, DLQ, or replacement for the approved outbox mechanism.
- No public Compose topology or deployment change.

## Decisions

### Isolated integration harness

Place the PoC in a dedicated test package and run it against the repository's PostgreSQL service or an equivalent isolated PostgreSQL container. Use Django's real `transaction.atomic` boundary and a minimal probe model/table; do not mock transaction commit behavior. A fake broker is allowed only as a deterministic acknowledgement/crash probe behind a narrow publisher interface, because the PoC tests ordering and failure windows rather than Kafka partitioning.

### Adapter boundary

Expose a small Outbox enqueue/publish port and keep the library's storage schema and APIs inside an adapter. The application-facing operation writes domain state and an Outbox record within one Unit of Work. The publisher performs broker I/O outside the database transaction and persists `published_at` only after acknowledgement.

### Failure-window probes

Model four explicit outcomes: database rollback, broker rejection/no acknowledgement, acknowledgement followed by process interruption before the mark-published commit, and restart/retry. Assert durable database state after each probe and accept duplicate broker delivery only when the stable message identity is preserved.

### Retry scope decision

Use the approved library's pending-record selection for bounded immediate re-publication. Delayed scheduling and `available_at` are explicitly outside MVP-0; lack of that API is not a compatibility failure. Do not add a replacement scheduler or queue.

### Version and evidence policy

Do not finalize dependency pins or declare compatibility from documentation alone. Record Python, Django, PostgreSQL, library, driver, and broker-probe versions in the result. The result must distinguish PASS, FAIL, and BLOCKED, and a missing Docker/database capability is BLOCKED rather than a partial pass.

## Risks / Trade-offs

- [Library API is only an abstraction] → inspect source/API and prove storage, acknowledgement, and immediate retry behavior before approving the seam.
- [Crash after broker ack creates duplicates] → preserve stable message identity and document at-least-once delivery; downstream idempotency is a later dependent requirement.
- [A database transaction is held across broker I/O] → separate enqueue transaction from publisher acknowledgement and assert transaction boundaries in tests.
- [Local Docker/task tooling is unavailable] → keep the package unimplemented until the required runner and isolated PostgreSQL evidence are available; record BLOCKED with the exact command error.

## Migration Plan

No production migration is introduced by this PoC. On PASS, carry the verified adapter contract and dependency/version evidence into the subsequent A3 implementation plan. On FAIL, preserve the report, stop dependent packages, and obtain user approval before changing the approved library or architecture.

## Open Questions

- None that can be deferred without changing the contract or selected approach. Delayed retry is explicitly excluded from this package.

## Deferred release control

`REL-001` is deferred to A3: the production outbox publisher must define and
test bounded sweep, attempt, claim/lease, concurrency, and rate-limit behavior
for immediate retry. POC01 proves compatibility and durability boundaries only;
it does not authorize a production publisher or a replacement delayed-retry
scheduler.
