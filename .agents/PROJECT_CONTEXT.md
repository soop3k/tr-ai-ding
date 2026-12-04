# Project execution context — tr[A]d[I]ng

This file configures development execution only. The product specification is authoritative. Determine the requested scope from the user, specification/README.md, the applicable approved stage documents, existing code and execution progress. Do not start a later stage without explicit approval.

## Repository paths
- Product overview: README.md.
- Product scope, architecture, approved decisions, technology choices, quality thresholds, package dependencies and acceptance: specification/README.md and applicable stage documents (README, DECISIONS, REQUIREMENTS, ARCHITECTURE, DATABASE, REST_API, KAFKA_EVENTS, POC, TESTING, ACCEPTANCE_CRITERIA, IMPLEMENTATION_PLAN, UI and machine-readable contracts where present).
- Change specifications: openspec/.
- Execution records: execution/<change-id>/; overall progress: execution/<requested-stage>/progress.md.
- Framework: .agents/workflows/ and .agents/scripts/.
- Native configuration: .codex/config.toml and .codex/agents/.
- Application: backend/, frontend/, infrastructure/, one compose.yml; all application dependencies in Docker. Application scripts may be introduced separately under scripts/ as required by the product specification.
- Polish UI; English code and engineering docs.
- Preserve existing orchestration files and user modifications during bootstrap; do not regenerate them.

## Quality commands

Use the applicable approved testing specification and the actual commands defined in the repository (Taskfile.yml and tasks/*.yml, package scripts, Docker Compose and test configuration). Use Go Task v3 as the common development entrypoint; discover tasks with `task --list-all` and verify their actual container runners before execution. See tasks/README.md. Never use a missing runner or placeholder as passing evidence. If required commands are missing, include their creation in the implementation plan. Record exact commands and results; never claim an unexecuted check passed. Run application checks in isolated containers as appropriate.

For application build/test tasks read specification/mvp-0/BUILD_AND_TEST.md and tasks/README.md. Use actual Dockerfile targets, locked dependencies and isolated Compose check runners. Build runtime/check images before mandatory checks; no host application dependency installation. Use task check:scaffold for implemented A0 scope and task check for full foundation. Serialize heavy build/Testcontainers/Playwright operations. Record missing mandatory commands as BLOCKED, never as PASS. Do not deploy or change host permissions automatically.
