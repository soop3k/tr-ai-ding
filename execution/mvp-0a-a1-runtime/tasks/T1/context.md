# Task Context — T1

Change / OpenSpec task reference: `mvp-0a-a1-runtime`, task 1.1.
Agent / role: named `backend_developer`.
Objective and non-goals: Add Django bootstrap, environment validation, `/health/live` and `/health/ready` internal endpoints, and migration-gated startup behavior. Do not add jobs, business endpoints, Kafka handlers, Flow, or Compose changes.
Base SHA / branch / absolute worktree: `a6465c0` / `mvp-0a-foundation-hardening` / `/home/soop3k/work/tr-ai-ding` (parent will provide isolated workspace if needed).
Approved sources + requirement IDs: change spec `runtime-substrate`; stage-A A-AC01; MVP-0 AC02 and F10 portions relevant to bootstrap.
Existing code and reuse evidence: backend currently contains manifests only; preserve A0 validator and lock structure.
Dependencies / completed handoffs: G1 approved; T1 is independent of T2 but must complete before T3.
Allowed write paths: `backend/config/**`, `backend/manage.py`, backend bootstrap unit/contract tests.
Forbidden paths and constraints: no `compose.yml`, dependency manifests/locks, execution records, OpenSpec artifacts, or unrelated files; no secrets.
Acceptance criteria (IDs): runtime-substrate migration-gated readiness and liveness requirements; A1-BDD-02/03.
Required test commands / environment: project backend test command defined by the implementation; isolated Python 3.12 environment; record exact commands and exit codes.
Expected output / Result Report: implementation diff, tests, migration-failure evidence, and report at `execution/mvp-0a-a1-runtime/results/T1.md`.
Correction iteration / prior findings: 0/5; no prior task findings.
Stop conditions / escalation: stop on dependency/architecture expansion or inability to demonstrate readiness gating; report BLOCKED.
