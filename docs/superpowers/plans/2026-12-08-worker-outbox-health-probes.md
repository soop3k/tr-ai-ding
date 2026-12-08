# Worker and outbox health probes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Replace the worker and outbox `UNKNOWN` health states with bounded live status from durable process heartbeats.

**Architecture:** Add one PostgreSQL heartbeat row per long-running role. The outbox publisher updates its row in its existing loop, and the FastStream worker updates its row from an application startup background task. The API reads freshness with a short bounded query and returns `UP` for fresh rows or `DOWN` with a safe reason for missing/stale rows.

**Tech Stack:** Django ORM and migrations, PostgreSQL, FastStream lifecycle hooks, Django REST Framework, Docker Compose.

**Spec:** `docs/superpowers/specs/2026-12-08-worker-outbox-health-probes-design.md`

## Global Constraints

- Preserve the existing aggregate health response shape and separate readiness behavior.
- Preserve Prometheus 7-day, Loki 1-week, and Jaeger 168-hour retention settings.
- Do not reopen or rerun completed observability PoCs.
- Do not add a new test scenario; use existing checks and a real running-stack health response.
- Recreate only affected application services after the migration; preserve persistent volumes.

## Review Focus

- Missing heartbeat: health must not claim `UP`; verify a safe `DOWN` detail through existing health behavior.
- Stale heartbeat: health must transition away from `UP` after the configured threshold; verify with the existing health unit seam if already present.
- Idle process: worker and publisher remain `UP` without job traffic; verify against the running stack.
- Process restart: a new instance replaces the old heartbeat and becomes `UP` after startup; verify service logs and live health.
- Database failure: health remains fail-closed and does not expose database exceptions; preserve existing health checks.

### Task 1: Durable heartbeat model and bounded health probe

**Files:**
- Create: `backend/jobs/migrations/<next>_processheartbeat.py`
- Modify: `backend/jobs/models.py`
- Modify: `backend/config/health.py`
- Modify: existing backend health test file only if current assertions require reconciliation

**Interfaces:**
- Produce `ProcessHeartbeat` keyed by role with `instance_id`, `heartbeat_at`, and `started_at`.
- Produce `touch_process_heartbeat(role, instance_id)` and a bounded role probe used by `HealthView`.

- [ ] Add the model and migration using the existing jobs database conventions.
- [ ] Implement a freshness threshold from existing settings/environment defaults, using safe `heartbeat_missing` and `heartbeat_stale` details.
- [ ] Replace the two hard-coded `UNKNOWN` components with the role probes while leaving API, database, Kafka, telemetry, aggregate status, and readiness logic unchanged.
- [ ] Run the existing focused backend health checks and formatting/type checks; do not add a new scenario.

### Task 2: Wire heartbeat updates into the long-running processes

**Files:**
- Modify: `backend/jobs/management/commands/publish_job_outbox.py`
- Modify: `backend/messaging/worker_app.py`
- Modify: `backend/config/settings.py` only for the bounded heartbeat interval/age settings if no existing settings seam applies

**Interfaces:**
- Consume `touch_process_heartbeat` from Task 1.
- Worker role uses FastStream startup/shutdown hooks and a cancellable periodic task.
- Publisher role touches before each loop iteration and waits using the existing poll interval.

- [ ] Give each process a stable per-instance identifier for its current container process.
- [ ] Update heartbeats at an interval shorter than the freshness threshold and cancel the worker task cleanly on shutdown.
- [ ] Keep `--once` behavior free of a persistent liveness claim.
- [ ] Run existing backend lint/format/import checks.

### Task 3: Apply and verify in the running stack

**Files:**
- Modify: `execution/mvp-0b/progress.md` with actual implementation and verification evidence

- [ ] Run the existing migration through the normal backend startup path without deleting volumes.
- [ ] Recreate only `backend`, `jobs-publisher`, `jobs-worker`, and `ingress` as needed.
- [ ] Query `/api/v1/system/health` through `http://127.0.0.1:18080` after the heartbeat interval and verify worker/outbox are `UP` with a fresh timestamp.
- [ ] Verify the existing UI reflects the live statuses and record any genuine limitation without repeating POC03.
