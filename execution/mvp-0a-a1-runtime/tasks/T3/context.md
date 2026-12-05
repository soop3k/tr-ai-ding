# Task Context — T3

Change / OpenSpec task reference: `mvp-0a-a1-runtime`, task 1.3.
Agent / role: named `docker_expert`.
Objective and non-goals: Add PostgreSQL, Kafka, backend, and ingress Compose services with named volumes, internal networks, health checks, and no direct internal host ports. Do not implement job behavior or full TLS/telemetry.
Base SHA / branch / absolute worktree: parent-integrated T1/T2 revision; parent provides exact SHA before dispatch.
Approved sources + requirement IDs: runtime-substrate Compose, persistence, migration, and ingress requirements; A1-BDD-01/04/05.
Existing code and reuse evidence: preserve `foundation-check`, A0 Docker hardening, `.env.example`, and existing Compose policy checks.
Dependencies / completed handoffs: T1 and T2 QG-1 PASS; exclusive ownership of Compose/runtime infrastructure.
Allowed write paths: `compose.yml`, `infrastructure/postgres/**`, `infrastructure/kafka/**`, `infrastructure/nginx/**`, narrowly scoped runtime env additions.
Forbidden paths and constraints: no business code, dependency lock rewrites, execution records, Docker socket mounts, public DB/Kafka/backend/telemetry/metrics ports.
Acceptance criteria (IDs): all runtime-substrate requirements; A1-BDD-01/04/05.
Required test commands / environment: rendered Compose config, Docker build/start/health/restart checks, direct-port negative checks; unique Compose project/volume names.
Expected output / Result Report: runtime diff and report at `execution/mvp-0a-a1-runtime/results/T3.md`.
Correction iteration / prior findings: 0/5; no prior task findings.
Stop conditions / escalation: stop if image/resource/security constraints cannot be met or if final HTTPS/Basic Auth scope is pulled into this skeleton.
