# Tasks

> **Acceptance reconciliation (2026-12-08):** The original aggregate B1/QG-2
> completion tasks 4.1 and 4.2 are superseded by the current MVP-0 criteria in
> `specification/mvp-0/POC.md`, `TESTING.md`, and `DECISIONS.md`. They remain
> unchecked as historical records and are not to be executed or relabeled as
> PASS. Current PoC acceptance reuses applicable task evidence and the single
> simplified POC03 real-job smoke; final application acceptance is handled by
> B6's consolidated integrated review.

## 1. Reconcile runtime seams and test ownership

- [x] 1.1 Audit the current outbox, inbox, worker, Flow, and telemetry modules against the B1 delta; preserve intentional POC04 harness deletions and record the owned write paths in the execution ledger; verify with `git status --short` and a reviewed path inventory.
- [x] 1.2 Add or update bounded real-service fixtures and failure controls without replacing runtime behavior; verify dependency locks, `pip check`, Compose config, and Ruff/type checks.

## 2. Complete messaging recovery proofs

- [x] 2.1 Prove POC01 crash/restart publication semantics, including broker interruption, acknowledgement-before-marking, header/key preservation, and republish of committed unmarked outbox rows; verify with isolated PostgreSQL/Kafka integration tests and an exact-revision POC01 report.
- [x] 2.2 Prove POC02 concurrent partition delivery, event-loop responsiveness, rebalance/restart, inbox atomicity, timeout/retry, manual recovery, and stale-write fencing; verify with real FastStream/Kafka/PostgreSQL tests and an exact-revision POC02 report.

## 3. Complete observability and Flow recovery proofs

- [x] 3.1 Prove POC03 REST-to-Flow trace/log correlation, persistent retention configuration, seven-day observability retention behavior, and exporter-failure isolation; verify through real Jaeger/Loki service queries and an exact-revision POC03 report.
- [x] 3.2 Extend the production Flow/worker path for POC04 recovery, retry, lease/fencing, durable step history, duplicate-effect prevention, and stale-attempt non-resumption; verify with backend runtime tests and an exact-revision POC04 report without restoring the deleted disposable harness.

## 4. B1 integration gate

- [ ] 4.1 Run the complete current-revision POC01–04 suite, required unit/integration/contract/architecture/BDD checks, coverage, lint, type, security, Docker, and strict OpenSpec validation; save commands, exit codes, versions, traces/logs, and limitations.
- [ ] 4.2 Obtain independent code, security, and integration/E2E review against the exact integrated revision; resolve mandatory findings, record QG-1/QG-2 PASS, and leave B2 explicitly gated until the parent accepts the feature gate.

## Workflow follow-up

- Archive this change only after exact-revision QG-2 PASS and parent verification.
- Recompute the MVP-0 DAG after B1; do not begin B2 until B1 is accepted.
