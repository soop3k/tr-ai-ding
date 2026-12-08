# B1 readiness inventory — 2026-12-07

Source: independent read-only code analysis at `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`, branch `mvp-0a-vertical-slice`, with the known dirty worktree preserved.

## Verdict

B1 is BLOCKED. Existing runtime seams are partial, but full POC01–04 current-revision evidence is missing. Historical reports are not reused as current PASS evidence.

## Inventory

- POC01: runtime outbox/UoW exists in `backend/jobs/application.py` and
  `backend/messaging/outbox.py`; current tests cover atomic insertion and
  publisher ordering. Missing broker-offline restart delivery, crash after
  Kafka ACK before `published_at`, and republish evidence.
- POC02: runtime consumer/outbox/worker adapters exist in
  `backend/messaging/consumer.py`, `outbox.py`, and `worker_app.py`; current
  tests include a real Kafka round trip and one production path. Missing three
  concurrent partitions, rebalance/restart, timeout/retry/manual recovery,
  and stale-write evidence.
- POC03: runtime propagation/instrumentation exists in
  `backend/telemetry/runtime.py` and `propagation.py`, with historical Jaeger
  correlation evidence. Missing current Loki correlation, persistent trace
  storage, seven-day retention, and telemetry-failure isolation evidence.
- POC04: runtime Flow/worker/step models exist in
  `backend/diagnostics/flow.py`, `backend/jobs/worker.py`, and
  `backend/jobs/models.py`; historical task reports record 18 passing tests.
  Current independent review was invalidated by checkout switching. The dirty
  tree deletes `tests/poc04/Dockerfile` and `tests/poc04/run.py`, and no current
  evidence covers 0B recovery/retry, lease/fencing, durable step history,
  duplicate-effect prevention, or stale-attempt non-resumption.

## Readiness disposition

Do not restore or overwrite the dirty POC04 paths automatically. Confirm their
ownership first, then prepare the exact B1 OpenSpec/plan artifacts and obtain
combined G1/G2 approval before implementation.
