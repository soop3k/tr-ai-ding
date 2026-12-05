# MVP-0A Foundation Hardening Design

## Intent

Recover the archived MVP-0A/P0 foundation to a valid QG-2 state without
discarding its existing implementation or starting A1 application work. The
foundation must be reproducible, container-verifiable, and safe enough to act
as the base for later runtime services.

## Goals

- Make the Compose `foundation-check` service execute the actual foundation
  contract rather than a readiness-only placeholder.
- Test the Dockerfile and container build context as part of the foundation
  contract.
- Replace stale or unsupported foundation dependency and image pins with
  supported, reproducibly locked versions where the current environment can
  verify them.
- Add integrity/audit checks and minimal container hardening appropriate to a
  check image.
- Reconcile execution evidence to the exact integrated revision and produce
  fresh independent review and Docker-build evidence.

## Non-goals

- No PostgreSQL, Kafka, Django/DRF runtime, FastStream worker, CrewAI Flow,
  frontend application, proxy, observability stack, or business behavior.
- No deployment, push, merge to another branch, or automatic credential setup.
- No deletion or rewriting of historical execution reports, approvals, or the
  preserved `codex-debug/` worktree content.

## Anti-goals

- Do not hide unavailable Docker or network checks behind static validation.
- Do not weaken acceptance criteria to accommodate missing tooling.
- Do not broaden the build context in a way that could copy `.env`, keys,
  credentials, VCS metadata, or debug artifacts.
- Do not upgrade dependencies merely for novelty when the resulting versions
  cannot be validated or are incompatible with the approved foundation.

## Selected approach

The selected approach is full foundation hardening. The Compose image will run
the same deterministic contract used by the host runner, with the build
context containing only the required foundation files and a `.dockerignore`
that excludes secrets and unrelated repository state. The contract test will
assert the Dockerfile, entrypoint, and service boundary in addition to the
existing manifests and lockfiles.

Python and frontend tooling will be updated to supported versions based on
available package metadata, with lockfiles regenerated and integrity/audit
checks added where the repository can run them. The image uses the approved
digest-pinned Python 3.12 Alpine base without package installation, runs as a non-root user, and
Compose applies read-only/no-new-privilege defaults without adding ports or
socket mounts. Host Compose-policy rendering and container snapshot validation
are complementary boundaries because the container has no Docker CLI or
socket.

Execution records will be updated append-only. Historical claims remain
unchanged, while the current verdict stays BLOCKED until the implementation,
independent reviews, and required Docker build/run checks pass at one exact
revision.

## Constraints and decisions

- Existing implementation files remain the starting point; changes are limited
  to A0 foundation files, tests, security tooling, and execution evidence.
- All implementation work is delegated to named specialists with disjoint
  ownership; the parent integrates and verifies.
- Test changes follow red-green-refactor where behavior changes. Configuration
  and generated lock updates are verified with deterministic checks.
- Docker daemon access is mandatory for the final QG-2 build/run evidence; a
  static Compose parse is not a substitute.
- The archived OpenSpec change remains immutable. The active hardening change
  is the approved non-destructive recovery path; unrelated `.codex/config.toml`
  state is excluded from its candidate, and `codex-debug/` is preserved and
  ignored.

## Acceptance

- Host and container foundation checks pass on the completed scaffold and fail
  when a required foundation file is absent.
- Compose contains only `foundation-check`, publishes no ports, mounts no
  Docker socket, and runs with the intended hardening settings.
- The Dockerfile uses a supported digest-pinned base and a non-root runtime;
  the build context excludes secrets and debug/VCS files.
- Dependency manifests and locks are internally consistent, supported, and
  checked by the available audit/integrity commands.
- Strict OpenSpec validation, independent code review, independent security
  review, Docker build/run, and applicable tests produce actual evidence for
  the exact integrated revision.
- QG-2 is recorded as PASS only if every mandatory check passes; otherwise it
  remains BLOCKED.

## Alternatives considered

1. Evidence-only recovery would be smaller but would leave the Compose
   validator and known security findings unresolved.
2. Minimal verifiability would fix the container contract and test coverage,
   but would leave dependency integrity and hardening gaps that later runtime
   work would inherit.
3. Full hardening, selected here, costs more work and may require package
   metadata/network access, but gives the foundation a defensible security and
   reproducibility baseline before A1.

## Open builder decisions

- Keep the selected Python 3.12 Alpine image digest and explicit `setuptools`
  build lock aligned with the implementation and validator.
- Keep any audit that cannot run because of external network or tool access as
  BLOCKED evidence rather than claiming success.
- If a requested security update changes approved product compatibility, stop
  and request a scope decision instead of silently substituting versions.
