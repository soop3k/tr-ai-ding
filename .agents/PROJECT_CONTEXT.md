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
The approved bootstrap scope must create and document actual reproducible local command targets (proposed Makefile interface: `make lint`, `make typecheck`, `make test-unit`, `make test-integration`, `make test-bdd`, `make test-e2e`, `make coverage`, `make security`, `make verify`). Until targets exist, inspect existing commands and report exact executed commands; do not claim absent targets work. Application commands run in Docker; use isolated Testcontainers resources as required. Read exact tool choices, testing requirements, coverage thresholds and CI policy from the applicable approved TESTING.md and DECISIONS.md. Run full acceptance suite for the requested development scope. Deployment manual, separately authorized.


## Operational constraints
6 Codex threads, depth 1. Proposed local scheduling caps: 3 concurrent write tasks, 1 resource-intensive test suite, 1 Docker build; serialize heavy tests/builds against each other on 12 GB VPS unless measured safe. Do not run test containers against live DB or reuse production volumes. Unknowns: domain/DNS, vCPU, disk, installed CLI versions, actual test commands before bootstrap. No secrets in reports. Failed PoC requires evidence and user decision. Use original agent model settings; new specialist agents inherit parent model with high effort. No unapproved substitutions.
