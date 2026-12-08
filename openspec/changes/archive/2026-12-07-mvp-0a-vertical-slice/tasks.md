# Tasks

## 1. Runtime foundation

- [x] 1.1 Create the React/Vite and Django/DRF runtime, Compose services, proxy route, environment template, native lockfiles, and Taskfile runners; verify `docker compose config`, frontend production build, Django checks, and a real proxied health response.
- [x] 1.2 Add PostgreSQL migrations/readiness and minimal Kafka KRaft configuration; verify isolated service startup and migration readiness without exposing internal service ports as the browser API.

## 2. Boundary proofs and reusable adapters

- [x] 2.1 Implement production outbox, inbox, tracing, FastStream, and Python-only CrewAI Flow adapters with focused tests; verify the applicable POC01–POC04 behavior against the real interfaces and record versions.
- [x] 2.2 Add BDD scenarios for accepted jobs, duplicate delivery, retry/fencing, terminal failure, and completed polling before application implementation; verify scenarios are discoverable by the configured runner.

## 3. Diagnostic job application

- [x] 3.1 Implement the jobs domain/application services, repositories, Unit of Work, migrations, and attempt fencing; verify unit and database integration tests for atomic creation, result persistence, retries, and stale-write rejection.
- [x] 3.2 Implement REST create/status/result endpoints with Problem Details and generated TypeScript contract; verify API contract tests, idempotent status reads, and unknown-job errors.
- [x] 3.3 Implement the publisher/worker path using the reusable adapters and CrewAI Flow; verify end-to-end completion, SHA-256 result, inbox deduplication, ack-after-commit, and terminal failure behavior.

## 4. Diagnostic UI and observability

- [x] 4.1 Implement the compact dark diagnostic UI with real REST calls, polling, loading/stale/error states, and no demo data; verify component tests and strict TypeScript/lint/build checks.
- [x] 4.2 Connect OpenTelemetry spans from REST through outbox, Kafka, worker, and Flow to Jaeger; verify trace correlation and absence of secrets in telemetry.
- [x] 4.3 Run the isolated browser E2E against the real Compose stack and verify a user can create a job and observe the deterministic completed result.

## 5. MVP-0A acceptance

- [x] 5.1 Run the applicable full unit, integration, BDD, contract, E2E, coverage, lint, type, security, Docker, and OpenSpec checks; verify MVP-0A acceptance criteria A-AC01–A-AC09 and save evidence.
- [x] 5.2 Complete independent code review and risk-required security review, reconcile findings, and record QG-1/QG-2 PASS at the integrated revision; do not begin MVP-0B without the separate Agent Framework Review and user acceptance.

## Workflow follow-up

- Archive this OpenSpec change only after QG-2 PASS at the integrated revision.
- Prepare the required Agent Framework Review report and request explicit acceptance before MVP-0B.
