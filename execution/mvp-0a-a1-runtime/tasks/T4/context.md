# Task Context — T4

Change / OpenSpec task reference: `mvp-0a-a1-runtime`, task 2.1.
Agent / role: named `test_generator` with `e2e_tester` support.
Objective and non-goals: Add isolated runtime startup, restart/persistence, migration-failure, readiness, and port-isolation tests. Do not modify production implementation.
Base SHA / branch / absolute worktree: parent-integrated T1–T3 candidate SHA; parent provides exact SHA before dispatch.
Approved sources + requirement IDs: runtime-substrate scenarios; A1-BDD-01..06; stage-A A-AC01 and applicable TESTING requirements.
Existing code and reuse evidence: extend existing foundation integration/container test style; preserve all current tests.
Dependencies / completed handoffs: T1–T3 QG-1 PASS.
Allowed write paths: runtime test fixtures, BDD glue, and test documentation only.
Forbidden paths and constraints: no production code, Compose, manifests, OpenSpec, or execution progress edits; use isolated resources and no secrets.
Acceptance criteria (IDs): A1-BDD-01..06 and runtime-substrate requirements.
Required test commands / environment: exact isolated Docker Compose/test command suite; probe `/health/live` and `/health/ready`; include expected negative migration/readiness and direct-port checks.
Expected output / Result Report: test diff, full output summary, and report at `execution/mvp-0a-a1-runtime/results/T4.md`.
Correction iteration / prior findings: 0/5; no prior task findings.
Stop conditions / escalation: report BLOCKED when Docker daemon or required test isolation is unavailable; do not substitute static config-only evidence.
