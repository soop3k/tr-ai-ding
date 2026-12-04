# Containerized build, development and test lifecycle

This is the implementation contract for A0 and subsequent increments, not evidence that images or runners already exist. Preserve existing local A0 code and reconcile changes through approved OpenSpec and plan revisions. Go Task is the common entrypoint; Docker Compose is the application runtime. Application dependencies must never require host Python, Node.js or npm. Host development tools are Git, Docker Engine/Compose, Go Task, Codex and OpenSpec (and their own installation prerequisites).

## Versioned repository assets

| Path | Responsibility |
|---|---|
| Taskfile.yml, tasks/*.yml | Discoverable deterministic build, test, quality and operations commands |
| backend/Dockerfile | Multi-stage Python image with explicit development/check and runtime targets |
| backend/.dockerignore | Exclude secrets, caches, virtualenvs, test outputs and unnecessary context |
| backend/requirements/ | pip-tools input and locked runtime/dev requirements |
| backend/pyproject.toml | Ruff, mypy, pytest markers and coverage configuration |
| frontend/Dockerfile | Node dependency/build/check stages and minimal static runtime |
| frontend/.dockerignore | Exclude node_modules, dist, secrets and unnecessary context |
| frontend/package.json, package-lock.json | npm scripts and locked dependencies |
| frontend configuration | TypeScript strict, Vite, ESLint, Prettier, Vitest and Playwright as applicable |
| compose.yml | Runtime services and opt-in checks profile, explicit networks/volumes and health/readiness |
| infrastructure/ | Proxy, infrastructure and isolated test configuration |
| scripts/ | Deterministic helpers when Taskfile alone is insufficient |

Introduce assets only when applicable to the current increment; all required assets for the full foundation must be versioned by 0B. No undocumented manual build steps or generated local-only configuration needed for reproducibility. Never commit credentials, dependency caches or test databases.

## Build architecture

```mermaid
flowchart TD
    Task["Go Task"] --> Compose["Docker Compose / BuildKit"]
    Compose --> PyDeps["Python locked dependencies"]
    PyDeps --> PyRuntime["Shared backend runtime image"]
    PyDeps --> PyCheck["Backend check image with dev tools"]
    PyRuntime --> API["Django API"]
    PyRuntime --> Worker["FastStream / CrewAI worker"]
    PyRuntime --> Outbox["Outbox publisher"]
    PyRuntime --> Maintenance["Maintenance"]
    Compose --> NodeDeps["Node npm ci"]
    NodeDeps --> Vite["TypeScript / Vite build"]
    Vite --> Static["Minimal static frontend image"]
    NodeDeps --> FECheck["Frontend check image"]
    Compose --> Browser["Playwright check image"]
    PyCheck --> Tests["Isolated checks and evidence"]
    FECheck --> Tests
    Browser --> Tests
```

- Backend: one shared runtime image for API, worker, outbox and maintenance; different service commands. Lock dependencies and install them in a cacheable layer before copying source. Runtime excludes dev/test dependencies; use a non-root runtime user where compatible. No secrets in build arguments or image layers.
- Frontend: copy package manifests first, install with npm ci, compile TypeScript and build Vite assets in Node stage; copy dist into minimal static-server runtime. No Node/npm required in runtime. Keep existing Nginx reverse proxy routing; static server does not call API.
- Pin compatible base image versions and dependency locks; document versions and update deliberately. Use BuildKit layer/cache mounts where useful. Cache dependency downloads and reuse images, never reuse stale source or skip required tests. Lockfile/base image changes require rebuild. Use explicit build targets and verify actual image contents.
- Keep one compose.yml and one documented runtime entrypoint; runtime services must not mount Docker socket, development source mounts or test-only tools. Use named volumes for persistent runtime data. Builds do not deploy automatically.

## Development and test runners

Opt-in Compose profile checks: backend-check, frontend-check, e2e-check, with development/check image targets, explicit working directories and test settings. Use current source bind mounts for fast edit/check loops when safe; dependency installations remain in images or isolated dependency volumes, not on host. Ensure mount does not mask required dependencies. No root-owned artifacts in the checkout where avoidable. Verify runner image corresponds to lockfiles before reuse. Check commands must work from repository root without manual shell setup.

Unit/static checks do not start production infrastructure. Testcontainers provisions isolated disposable PostgreSQL/Kafka for integration and BDD as required. Only an authorized trusted test runner may use Docker daemon; no socket in runtime. E2E provisions an isolated stack with unique Compose project/network/volumes and test environment, readiness checks, Playwright browsers matching package version, and cleanup restricted to its own resources. Never point tests at live application data. No volume pruning or destructive host permission changes.

## Execution and evidence

1. Verify repository revision, Task version, Docker access, Compose config, lockfiles, available task definitions and actual runner services.
2. Build applicable runtime/check images; record command, exit status, revision and image identity. A0 requires actual scaffold runtime/check image builds for implemented runners, not only config validation.
3. Run applicable unit/static checks, integration/BDD/contracts/E2E and coverage using Taskfile; keep approved 90/90/80 coverage thresholds and strict quality requirements. Missing future checks are explicitly out of current approved scope, not PASS. Missing mandatory runner/test/build blocks the gate.
4. Serialize expensive builds, Testcontainers and browser workloads on the shared VPS; parallelize independent source work only when safe. Do not stop or change an existing running stack without authorization. Record resource observations and optimize using measured results.
5. Collect independent review and security evidence at the same integrated revision. Only PASS permits OpenSpec archive and merge approval. No automatic deployment.
6. Explicitly authorized deployment: approved revision, environment configuration and readiness; task docker:up (or equivalent documented Compose command), health/smoke checks and logs. Preserve volumes and verify migration compatibility. Operational commands are never dependencies of quality checks.

For full foundation, task check must build check images before running checks and build runtime images, with nonzero exit propagated; all mandatory checks must be implemented and executed. A0 uses a bounded scaffold gate (task check:scaffold) wired to actual available scaffold checks and images; no fake or empty checks. The actual scaffold-specific verification script/commands must be derived from existing code during A0 and reviewed. See [task runner integration](../../tasks/README.md), [testing](TESTING.md), [runbook](RUNBOOK.md).

## Recovery of local A0

If A0 already exists locally, inspect its Dockerfiles, package scripts, Makefile, Compose, OpenSpec archive and progress before editing. Map existing commands to Taskfile; preserve working implementation and historical evidence. Reconcile previously blocked gates without resetting local work. New or changed acceptance scope requires the appropriate explicit G1/G2 approval; do not mark tasks complete merely because these instructions exist.
