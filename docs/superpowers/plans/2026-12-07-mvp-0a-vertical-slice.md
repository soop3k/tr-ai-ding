# MVP-0A Vertical Slice Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver MVP-0A: a real React-to-Django diagnostic job that persists, publishes through Kafka, executes through a Python-only CrewAI Flow, and returns a traceable SHA-256 result.

**Architecture:** A React/Vite UI calls Django/DRF only through a reverse proxy. Django persists jobs and an outbox in PostgreSQL; a publisher sends committed commands to Kafka; a FastStream worker consumes with inbox deduplication and attempt fencing, then invokes a deterministic CrewAI Flow and stores the result. OpenTelemetry correlates the path into Jaeger.

**Tech Stack:** Python/Django/DRF, PostgreSQL, Kafka KRaft, FastStream, CrewAI Flow, OpenTelemetry/Jaeger, React/TypeScript/Vite, Docker Compose, Nginx, Go Task.

**Spec:** `specification/mvp-0/stage-a/{SCOPE.md,IMPLEMENTATION_PLAN.md,ACCEPTANCE_CRITERIA.md}`, `specification/mvp-0/{DECISIONS.md,REST_API.md,DATABASE.md,KAFKA_EVENTS.md,OBSERVABILITY.md,TESTING.md}`, and `openspec/changes/mvp-0a-vertical-slice/`.

## Global Constraints

- MVP-0A is a required vertical slice; MVP-0B cannot begin before Agent Framework Review acceptance.
- All browser communication is REST through the proxy; no WebSocket/SSE, broker, or database access from the UI.
- All MVP-0 application jobs execute through a Python-only CrewAI Flow with no LLM or model key.
- Job creation and outbox insertion are atomic; inbox acknowledgment occurs only after the business transaction commits.
- Reusable runtime behavior lives in `backend/` and `frontend/src/`, never in test directories.
- Use native package managers and lockfiles; do not create custom dependency/hash validators.
- Run the repository’s actual Taskfile/container checks and record exact commands and exit codes.

## Review Focus

- Duplicate Kafka delivery must not duplicate a completed result; covered by the inbox/worker integration task.
- A stale worker must not overwrite a newer fenced attempt; covered by the attempt repository tests.
- A rolled-back job must not publish an outbox command; covered by the transaction integration task.
- API or polling failure must render an error rather than fabricated UI success; covered by UI tests and browser E2E.
- Telemetry must not leak credentials while preserving correlation; covered by tracing tests and security review.

## File Ownership and DAG

- Foundation owner: `backend/config/`, `frontend/`, `compose.yml`, proxy config, manifests, Taskfile additions, and foundation tests. Depends on none.
- Messaging/Flow owner: `backend/platform/` and `backend/telemetry/` plus POC tests. Depends on foundation and selected compatible package versions.
- Jobs owner: `backend/jobs/`, migrations, API views/serializers/URLs, and backend job tests. Depends on boundary proofs.
- UI owner: `frontend/src/` and frontend tests. Depends on the REST contract.
- Independent test owner: BDD, integration, contract, and E2E verification only; may not implement missing runtime behavior.
- Parent owns Git, integration, execution records, gates, and all mechanical corrections.

## Execution Tasks

### Task 1: Foundation vertical slice

Write failing health/API smoke tests first, then implement the minimal React/Vite and Django/DRF services, Compose/proxy route, environment template, lockfiles, and Taskfile runners. Verify native frontend build, Django checks, Compose config, and a real proxied health response.

### Task 2: Persistence and messaging boundaries

Write failing integration/BDD scenarios for transaction rollback, outbox publication, inbox deduplication, and ack-after-commit. Implement PostgreSQL migrations, outbox/inbox adapters, minimal Kafka KRaft/FastStream wiring, and trace propagation. Run POC01–POC04 before depending on each adapter; stop for approval if a required compatibility PoC fails.

### Task 3: Diagnostic job execution

Write failing unit/integration tests for job creation, deterministic SHA-256 Flow execution, retries, fencing, terminal failure, and status/result responses. Implement production jobs domain/application/infrastructure/presentation modules and generated API types. Verify real Kafka-to-worker completion and contract behavior.

### Task 4: UI and end-to-end observability

Write failing component tests for create/poll/loading/stale/error states. Implement the diagnostic UI with real REST calls and connect trace spans. Verify strict frontend checks, Jaeger correlation, and browser E2E against a real Compose stack.

### Task 5: Acceptance and independent review

Run all applicable MVP-0A checks, coverage thresholds, security checks, and OpenSpec strict validation. Dispatch an independent code reviewer and security reviewer as required by risk. Fix only evidence-backed findings within the FAST correction budget, then record QG-1/QG-2 and A-AC01–A-AC09 evidence.

## Approval State

- Design approval: received from user on 2026-12-07.
- Exact artifact approval: pending user confirmation of the hashes recorded after validation below.
- MVP-0B approval: not requested; blocked until MVP-0A acceptance and Agent Framework Review.
