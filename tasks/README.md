# Development task runner

Go Task v3 is a host development tool; install from https://taskfile.dev/installation/ using an approved installation method. Python, Node, npm, Django, React, TypeScript, Playwright and their dependencies run in containers, not on the host. Discover commands with `task --list-all`.

## Integration contract

This checkout contains the task definitions, not the application scaffold. Wire each relevant task to real application services as they are implemented. Bootstrap only what the first running slice needs. Do not invent a successful result or discard already implemented code. Adapt command names to verified existing scripts if needed, retaining the public task names and equivalent checks.

- One compose.yml, profile checks: backend-check (development Python image with locked dev tools and source working directory), frontend-check (Node development image with npm ci and frontend source), e2e-check (Playwright image with compatible browsers and isolated test stack). Services must have appropriate working directories and command entrypoints, no production credentials/data. No host dependency install.
- Backend: Ruff, mypy/django-stubs, pip-audit, pytest markers unit/integration/bdd/contract/architecture registered and actually selected by tests; coverage config enforces approved 90% domain/use cases separately and 80% backend overall. The generic coverage command alone does not enforce separate thresholds: use existing coverage tooling/configuration to enforce the thresholds before the applicable gate PASS. Django checks and migration checks use test settings.
- Frontend package scripts: lint (ESLint), format:check (Prettier), typecheck (tsc strict), test:unit (Vitest non-watch), build (Vite), contracts:check (regenerate client and compare without silently changing tracked files), test:e2e (Playwright non-watch).
- Testcontainers integration and E2E require isolated networks, volumes, DB and Kafka; only trusted test runner can access Docker daemon with authorization, never production app services. E2E runner must provision isolated dependencies and clean only its own test resources; do not bind it to a live stack. Validate service definitions before enabling these commands.
- All full checks run sequentially. Missing services/scripts/tests or denied Docker access must fail or be BLOCKED, never silently skip. Do not use --force, ignore errors, or npm --if-present to bypass required checks.
- Full `task check` is the final application suite, not a claim that every future component exists in A0. For A0 select the approved scaffold checks and actual image builds; record exact commands and exit codes. Add stage-specific tasks as implementation becomes available. Preserve required pre-commit and contract checks; wire any remaining checks into the appropriate task before full acceptance.
- Migrate/up/down are explicit operational tasks, not automatic quality gate dependencies. No destructive volume removal. Use only authorized development environment.
- No custom lockfile/hash/version parser or foundation contract harness. Use pip-tools, pip, npm, Docker and existing linters/auditors directly; do not make verification of these tools a separate implementation project.

No runtime checks are claimed by the presence of this directory.

## Docker image version policy
Project policy: explicit versioned Docker image tags are sufficient for all runtime, build and test images (including frontend and Jaeger). Floating `latest` and unversioned references are not accepted. SHA256 image digest pinning, immutable tags and bit-for-bit reproducible image identity are not required. A versioned tag being mutable or lacking a digest is not a blocker or defect by itself. Keep native builds, dependency locks, security checks and evidence for the actual execution; address concrete compatibility/security failures. Do not introduce digest lookup/verification scripts, custom validators, or additional gates. The user decision supersedes stricter derived OpenSpec/task/review requirements (including EC-007); reconcile those artifacts and affected approvals under the normal workflow, then resume implementation.
