# runtime-foundation Specification

## Purpose

Provides a reproducible and isolated foundation from which the MVP-0A vertical slice can be built and verified consistently across clean checkouts.

## Requirements

### Requirement: Repository foundation is reproducible

The repository SHALL provide the declared backend, frontend, and infrastructure roots together with compatible dependency manifests and complete lockfiles that can be inspected and used without relying on undeclared local files.

#### Scenario: Clean checkout exposes the foundation

- **WHEN** a developer checks out the repository without generated application files
- **THEN** the expected foundation directories, manifests, lockfiles, environment template, and container contract inputs are present and contain no secrets

#### Scenario: Lock drift is rejected

- **WHEN** a manifest and its lockfile disagree or a required integrity record is absent
- **THEN** the deterministic foundation check exits non-zero and identifies the invalid artifact

### Requirement: Foundation checks are container-oriented

The repository SHALL provide a documented Compose-based entry point whose `foundation-check` service executes the same deterministic foundation contract as the host runner and exits non-zero on any contract failure.

#### Scenario: Foundation smoke check succeeds in both environments

- **WHEN** the documented host check and the freshly built Compose service run on a complete checkout
- **THEN** both execute the foundation contract and exit successfully

#### Scenario: Foundation smoke check succeeds

- **WHEN** the documented foundation check is run from a clean checkout with the declared tooling available
- **THEN** configuration parsing, manifest presence, and scaffold checks complete successfully with a non-zero exit on failure

#### Scenario: Missing contract input fails in both environments

- **WHEN** an isolated check fixture lacks a required Dockerfile, entrypoint, manifest, lock, or scaffold file
- **THEN** the corresponding host/container contract exits non-zero rather than reporting readiness

### Requirement: Foundation does not expose unfinished services

The A0 foundation SHALL not expose an unauthenticated business API, database, broker, or unfinished application endpoint as a usable runtime service, and its check container SHALL run with least-privilege defaults.

#### Scenario: Unfinished runtime remains closed

- **WHEN** the A0 Compose configuration is inspected or started
- **THEN** it contains only `foundation-check`, publishes no ports, mounts no Docker socket, and applies read-only/no-new-privilege isolation

#### Scenario: Check image is hardened

- **WHEN** the built check image metadata and runtime are inspected
- **THEN** it uses a supported digest-pinned base, runs as non-root, excludes secrets/VCS/debug files from its context, and has no unnecessary network or Linux capabilities
