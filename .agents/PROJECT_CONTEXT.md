# Project execution context — tr[A]d[I]ng

This file configures development execution only. The product specification is authoritative. Determine the requested scope from the user, specification/README.md, the applicable approved stage documents, existing code and execution progress. Do not start a later stage without explicit approval.

## Repository paths
- Product overview: README.md.
- Product scope, architecture, approved decisions, technology choices, quality thresholds, package dependencies and acceptance: specification/README.md and applicable stage documents (README, DECISIONS, REQUIREMENTS, ARCHITECTURE, DATABASE, REST_API, KAFKA_EVENTS, POC, TESTING, ACCEPTANCE_CRITERIA, IMPLEMENTATION_PLAN, UI and machine-readable contracts where present).
- Change specifications: openspec/.
- Execution records: execution/<change-id>/; overall progress: execution/<requested-stage>/progress.md.
- Development integration: .agents/skills/openspec-omx/; .agents/scripts/openspec-omx.py is an optional read-only compatibility helper. OMX setup: .agents/OMX_EXPERIMENT.md.
- Native configuration: .codex/config.toml; OMX-managed roles are supplied by the installed runtime/setup. No repository-maintained custom agent TOMLs. Historical execution records may name retired roles; these are evidence, not live dispatch configuration.
- Application: backend/, frontend/, infrastructure/, one compose.yml; all application dependencies in Docker. Application scripts may be introduced separately under scripts/ as required by the product specification.
- Polish UI; English code and engineering docs.
- Preserve existing orchestration files and user modifications during bootstrap; do not regenerate them.

## Quality commands

Use the applicable approved testing specification and the actual commands defined in the repository (Taskfile.yml and tasks/*.yml, package scripts, Docker Compose and test configuration). Use Go Task v3 as the common development entrypoint; discover tasks with `task --list-all` and verify their actual container runners before execution. See tasks/README.md. Never use a missing runner or placeholder as passing evidence. If required commands are missing, include their creation in the implementation plan. Record exact commands and results; never claim an unexecuted check passed. Run application checks in isolated containers as appropriate.

The openspec-omx skill integrates native OMX interview and planning with OpenSpec. Native OMX owns planning, coordination and review; actual OMX Team workers implement application changes, including single-task execution. The leader does not directly implement. The old framework is retired; remaining workflow files are redirects only. Existing approved product quality criteria apply. Existing product thresholds and stage approvals remain unchanged.

Production source placement: backend reusable behavior belongs in the approved backend application packages (domain/application/infrastructure/presentation as applicable); React/TypeScript runtime behavior belongs in frontend/src or the approved existing frontend source root. Test directories and colocated test files contain verification, fixtures and test-only helpers, never reusable runtime implementations. Preserve approved package layout; do not create arbitrary new top-level modules just to satisfy this rule.

## Docker image version policy
Project policy: explicit versioned Docker image tags are sufficient for all runtime, build and test images (including frontend and Jaeger). Floating `latest` and unversioned references are not accepted. SHA256 image digest pinning, immutable tags and bit-for-bit reproducible image identity are not required. A versioned tag being mutable or lacking a digest is not a blocker or defect by itself. Keep native builds, dependency locks, security checks and evidence for the actual execution; address concrete compatibility/security failures. Do not introduce digest lookup/verification scripts, custom validators, or additional gates. The user decision supersedes stricter derived OpenSpec/task/review requirements (including EC-007); reconcile those artifacts and affected approvals under the normal workflow, then resume implementation.
