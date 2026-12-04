# Design

## Context

See `proposal.md` for motivation. The checkout currently contains specifications and agent tooling but no `backend/`, `frontend/`, `infrastructure/`, Compose file, dependency manifests, or application test runners. MVP-0A requires Docker-based execution and explicitly forbids starting later slices before their dependency gates.

## Goals / Non-Goals

**Goals:**

- Make the intended monorepo layout concrete without pretending that later services exist.
- Pin the initial toolchain sufficiently for later PoCs to record compatible versions.
- Provide one safe Compose entry point and checks that fail clearly when the scaffold is incomplete.

**Non-Goals:**

- No Django models, DRF endpoints, PostgreSQL/Kafka services, worker, CrewAI Flow, React screen, reverse proxy, or telemetry runtime.
- No dependency substitution for the approved MVP-0 technologies.
- No deployment, push, secret provisioning, or remote VPS configuration.

## Decisions

- Use separate backend and frontend manifests because the approved stack is Python/Django/DRF plus React/TypeScript/Vite.
- Keep Compose limited to a foundation/check service until A1 approves infrastructure services; this avoids exposing unfinished infrastructure and keeps A0 independently verifiable.
- Keep quality commands as explicit Make targets/scripts so later packages can extend them without changing the user-facing entry point.
- Use `.env.example` only for documented non-secret defaults; real `.env` files remain ignored.

## Risks / Trade-offs

- [Dependency versions may be incompatible with later PoCs] → Record versions in lockfiles and validate compatibility in A1/A2 before implementing dependent adapters.
- [A0 checks may be too weak to prove runtime readiness] → Limit their claim to scaffold integrity; A1 adds isolated startup and migration checks.
- [Compose may be mistaken for a runnable vertical slice] → Document that later services are intentionally absent and keep the smoke check explicit.

## Migration Plan

Create the foundation files on the feature branch. Later A1 changes extend the existing Compose and runner contracts. Rollback is a normal branch revert because no persistent runtime data or migrations are introduced.
