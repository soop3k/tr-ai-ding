# Task Context — T3-correction

Change / OpenSpec task reference: `mvp-0a-a1-runtime`, task 1.3 integration correction.
Agent / role: named `python_expert` or `docker_expert`.
Objective and non-goals: Adapt the canonical A0 foundation validator and its regression harness so the approved A1 Compose model (foundation-check plus postgres, kafka, backend, ingress) is accepted while all existing security restrictions remain enforced. Do not weaken the validator and do not implement new runtime behavior.
Base SHA / branch / absolute worktree: current shared working tree after T3; parent supplies exact state.
Approved sources + requirement IDs: runtime-substrate reproducibility/isolation requirements; A1-BDD-01/05/06; existing A0 foundation contract.
Existing code and reuse evidence: `scripts/foundation-contract.py`, `scripts/check-foundation.sh`, and `tests/foundation/test_foundation_integration.sh`; current failure is the stale exact-one-service assertion.
Dependencies / completed handoffs: T1/T2 PASS; T3 runtime Compose implementation present; parent reproduced wrapper failure and 39/40 integration result.
Allowed write paths: `scripts/foundation-contract.py`, `scripts/check-foundation.sh` only if required, `tests/foundation/**` contract/integration expectations, and this result report.
Forbidden paths and constraints: no backend source, dependency locks, Compose, `.env.example`, OpenSpec, or unrelated execution files; preserve all A0 negative security checks; no acceptance of arbitrary extra services.
Acceptance criteria (IDs): A1-BDD-01, A1-BDD-05, A1-BDD-06; existing foundation regression command exits 0.
Required test commands / environment: `./scripts/check-foundation.sh`, foundation contract/integration/container suites, rendered Compose policy checks, Python/shell syntax checks; record all exit codes.
Expected output / Result Report: `execution/mvp-0a-a1-runtime/results/T3-correction.md` with exact diff, red reproduction, green verification, and concerns.
Correction iteration / prior findings: T3 correction 1/5.
Stop conditions / escalation: stop if preserving A0 security requires a spec change or if arbitrary service admission would be needed; report BLOCKED.
