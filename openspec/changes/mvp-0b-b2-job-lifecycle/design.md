# Design

## Context

The current backend already has durable Job, JobAttempt, JobStep, Inbox, and Outbox records, a fenced worker, a manual retry route, and a maintenance module. This change completes and reconciles those seams as one application lifecycle, using the existing PostgreSQL transaction boundaries and Kafka command path. POC03 evidence and monitoring services are explicitly outside this change.

## Goals / Non-Goals

**Goals:**

- Make attempt/step history and recovery states complete, stable, and safe for later REST and UI consumers.
- Keep retry generation, lease ownership, inbox resolution, and terminal finalization atomic and fenced.
- Make maintenance idempotent and safe around unresolved messaging records.
- Preserve existing API compatibility where the current contract is already valid.

**Non-Goals:**

- No new broker, database, telemetry, dashboard, proxy, or Testcontainers infrastructure.
- No new job types, LLM calls, DLQ, scheduler product, or business-market data.
- No rerun or modification of completed POC03 verification.

## Decisions

1. **Reuse the existing durable models and transaction seams.** Adding a second execution store would split fencing and history. The existing JobAttempt/JobStep records remain the source of truth; migrations are limited to genuinely missing fields or constraints.

2. **Use generation plus lease ownership for fencing.** A worker may finalize only when its job generation, active execution, and lease ownership still match. This preserves the already-proven stale-write invariant and avoids distributed locks.

3. **Keep automatic retry bounded and manual retry explicit.** Recoverable failures use the configured attempt policy; once exhausted, the job is terminal. INTERRUPTED jobs are recoverable only through the existing idempotent retry route, making operator intent visible.

4. **Treat retention as a database maintenance concern.** Cleanup runs in bounded batches and checks terminal state plus unresolved outbox dependencies before deletion. It does not alter telemetry retention or delete Inbox records needed by the replay horizon.

5. **Publish contract changes from the backend outward.** REST representations and the generated TypeScript client are updated only after the domain behavior is stable; B3 owns broader contract completion.

## Risks / Trade-offs

- [Risk] A maintenance run can race with a worker heartbeat. → Lock the job/attempt transactionally and recheck lease timestamps before changing state.
- [Risk] Cleanup can remove records needed for a replay or audit. → Require terminal state and resolved outbox dependencies, use the configured technical-job retention, and preserve deduplication records through the approved replay horizon.
- [Risk] Existing clients may assume a narrower history representation. → Add fields/endpoints compatibly and keep safe error serialization bounded.

## Migration Plan

Apply any required Django migrations through the existing backend startup path, deploy the backend and worker together, then use the existing real job path for a bounded smoke of the new lifecycle. Rollback is the previous application image; do not remove persistent volumes or alter retention settings.
