# Task Context — T2

Change / OpenSpec task reference: `mvp-0a-a1-runtime`, task 1.2.
Agent / role: named `python_expert` with `docker_expert` review.
Objective and non-goals: Add pinned runtime dependency manifests/locks and backend/runtime Dockerfile inputs using A0 hardening conventions. Do not add application behavior or Compose services.
Base SHA / branch / absolute worktree: `a6465c0` / `mvp-0a-foundation-hardening` / `/home/soop3k/work/tr-ai-ding`.
Approved sources + requirement IDs: runtime-substrate reproducibility requirement; A0 lock and image rules.
Existing code and reuse evidence: reuse `backend/requirements/{build,base,dev}.{in,txt}`, `backend/pyproject.toml`, and foundation Docker conventions.
Dependencies / completed handoffs: G1 approved; T2 is independent of T1, and T3 depends on T2.
Allowed write paths: backend dependency manifests/locks and backend/runtime Dockerfile/build-context inputs only.
Forbidden paths and constraints: no `compose.yml`, backend source, execution records, OpenSpec artifacts, mutable image tags, or unapproved technology substitutions.
Acceptance criteria (IDs): reproducible-dependency requirement; A1-BDD-06.
Required test commands / environment: Python 3.12 hash-enforced install, `pip check`, applicable `pip-audit`, Docker build/contract checks; record exact outputs.
Expected output / Result Report: dependency/image diff, audit evidence, and report at `execution/mvp-0a-a1-runtime/results/T2.md`.
Correction iteration / prior findings: 0/5; no prior task findings.
Stop conditions / escalation: stop on lock/audit failure, image incompatibility, or need for mutable package installation.
