# Proposal

## Why

MVP-0A proves the happy-path diagnostic slice, but the full MVP-0B acceptance
requires current-revision proof of crash/restart, rebalance, recovery, durable
telemetry, and fenced CrewAI execution. B1 is the dependency gate before the
remaining jobs, API, UI, and operations work can be implemented safely.

## What Changes

- Reconcile and extend the existing runtime PoC01–04 seams without restoring
  the intentionally deleted disposable POC04 harness files.
- Add real-service verification for outbox crash/restart and republish,
  FastStream concurrency/rebalance/recovery, and CrewAI retry/lease/fencing and
  durable step history.
- Complete observability proof for trace propagation, Loki correlation,
  retention configuration, and telemetry-failure isolation.
- Record exact lock/image versions, commands, results, traces/log evidence,
  limitations, and current-revision independent review evidence.
- Preserve the existing diagnostic-job REST/UI contract and the 0A behavior;
  no DLQ, Redis, LLM provider, or replacement queue is introduced.

## Capabilities

### New Capabilities

<!-- No new top-level capability; B1 completes requirements of diagnostic-job. -->

### Modified Capabilities

- `diagnostic-job`: strengthen execution, atomic messaging, and telemetry
  requirements with restart/rebalance/recovery, fencing, durable step history,
  retention, and telemetry-failure-isolation scenarios.

## Impact

Affected areas are `backend/jobs`, `backend/messaging`, `backend/diagnostics`,
`backend/telemetry`, Compose observability services, and their real-service
integration/PoC tests and execution evidence. The intentional deletions of
`tests/poc04/Dockerfile` and `tests/poc04/run.py` remain unchanged. No public
API shape change is planned.

## Current acceptance reconciliation

The original aggregate B1/QG-2 gate and extended PoC matrix are superseded by
the current MVP-0 criteria. B1 does not reopen those scenarios or act as a
global implementation gate; existing applicable PoC/product evidence is
reused, with the simplified POC03 real-job smoke as the observability criterion.
