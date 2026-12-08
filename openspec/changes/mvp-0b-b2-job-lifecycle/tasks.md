# Tasks

## 1. Reconcile current lifecycle implementation

- [x] 1.1 Compare the current Job/JobAttempt/JobStep/RetryRequest/Inbox/Outbox models and migrations with the B2 delta; identify only missing behavior and avoid reopening accepted POC seams. Reconciled current models and found only step serialization, retry replay response, and maintenance scheduling gaps.
- [x] 1.2 Verify the current application, worker, and maintenance command boundaries against the approved retry, timeout, interruption, fencing, and retention invariants. Existing transactional worker/fencing/lease/cleanup primitives were retained; the maintenance command now schedules both approved maintenance operations.

## 2. Complete durable job behavior

- [x] 2.1 Implement any missing bounded retry, timeout, and terminal-failure transitions through the existing transactional application services. Existing bounded transitions were retained and verified by the passing diagnostic job unit suite.
- [x] 2.2 Complete durable step/attempt result serialization, history ordering, safe error fields, and trace/correlation exposure. Execution responses now include sanitized durable step records and the OpenAPI/TS contract is aligned.
- [x] 2.3 Complete manual retry idempotency and stale-generation fencing for late worker results. Retry replays now return the stored accepted response; existing fencing and retry tests pass.
- [x] 2.4 Add only the migrations required by the reconciled model contract; preserve existing data and startup migration behavior. Added the generated JobStep status-label migration; migration check passes.

## 3. Complete maintenance behavior

- [x] 3.1 Implement or reconcile the lease-recovery command so expired work becomes INTERRUPTED without resuming stale attempts. Existing transactional reaper and fencing behavior is retained and covered by the passing unit suite.
- [x] 3.2 Implement or reconcile bounded terminal-job cleanup with unresolved-outbox and replay-protection safeguards. Existing cleanup guard remains unchanged and is now scheduled by the maintenance command.
- [x] 3.3 Integrate maintenance scheduling through the existing jobs-maintenance service without changing telemetry retention or adding infrastructure. The existing watch loop now runs both approved maintenance operations.

## 4. Verify and integrate

- [x] 4.1 Run the applicable existing unit, contract, architecture, migration, lint, type, and focused integration checks for changed behavior; do not rerun POC03. Results are recorded in execution/mvp-0b-b2-job-lifecycle/result.md.
- [x] 4.2 Obtain independent code/security review proportional to the lifecycle and persistence changes, record the pending B1 review separately, and resolve findings within the approved correction budget. Both independent reviews initially found the same cleanup-retention/race defect and missing interruption duration; the corrections were targeted re-reviewed and passed.
- [x] 4.3 Record exact-revision evidence and request B2 task/package acceptance before starting dependent B3 contract expansion. Exact evidence is recorded and package acceptance is requested; both B2 independent reviews pass.
