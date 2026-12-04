# Development task runner

Go Task v3 is a host development tool; install from https://taskfile.dev/installation/ using an approved installation method. Python, Node, npm, Django, React, TypeScript, Playwright and their dependencies run in containers, not on the host. Discover commands with `task --list-all`.

## Integration contract

This checkout contains the task definitions, not the application scaffold. The A0 implementation must inspect existing local code and wire these tasks to real Docker Compose services and package configuration. Do not invent a successful result or discard already implemented code. Adapt command names to verified existing scripts if needed, retaining the public task names and equivalent checks.

- One compose.yml, profile checks: backend-check (development Python image with locked dev tools and source working directory), frontend-check (Node development image with npm ci and frontend source), e2e-check (Playwright image with compatible browsers and isolated test stack). Services must have appropriate working directories and command entrypoints, no production credentials/data. No host dependency install.
- Backend: Ruff, mypy/django-stubs, pip-audit, pytest markers unit/integration/bdd/contract/architecture registered and actually selected by tests; coverage config enforces approved 90% domain/use cases separately and 80% backend overall. The generic coverage command alone does not enforce separate thresholds: implement and test the required threshold checks before gate PASS. Django checks and migration checks use test settings.
- Frontend package scripts: lint (ESLint), format:check (Prettier), typecheck (tsc strict), test:unit (Vitest non-watch), build (Vite), contracts:check (regenerate client and compare without silently changing tracked files), test:e2e (Playwright non-watch).
- Testcontainers integration and E2E require isolated networks, volumes, DB and Kafka; only trusted test runner can access Docker daemon with authorization, never production app services. E2E runner must provision isolated dependencies and clean only its own test resources; do not bind it to a live stack. Validate service definitions before enabling these commands.
- All full checks run sequentially. Missing services/scripts/tests or denied Docker access must fail or be BLOCKED, never silently skip. Do not use --force, ignore errors, or npm --if-present to bypass required checks.
- Full `task check` is the final application suite, not a claim that every future component exists in A0. For A0 select the approved scaffold checks and actual image builds; record exact commands and exit codes. Add stage-specific tasks as implementation becomes available. Preserve required pre-commit and contract checks; wire any remaining checks into the appropriate task before full acceptance.
- Migrate/up/down are explicit operational tasks, not automatic quality gate dependencies. No destructive volume removal. Use only authorized development environment.
- When migrating an existing local Makefile, compare each target with the equivalent Taskfile command, preserve functionality and evidence, remove Makefile only after migration checks. Update applicable OpenSpec and plan with approval where semantic changes occur.

No runtime checks are claimed by the presence of this directory.

The mandatory [containerized lifecycle contract](../specification/mvp-0/BUILD_AND_TEST.md) defines Dockerfile targets, caching, source mounts, isolated runners and evidence. `task check:scaffold` is the A0 entrypoint; implement `scripts/check-scaffold.sh` from actual approved scaffold checks, do not create an empty success script. `task check` builds runtime and check images before full verification. Neither command deploys the application.
