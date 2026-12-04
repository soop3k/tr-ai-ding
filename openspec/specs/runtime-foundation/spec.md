# runtime-foundation Specification

## Purpose

Provides a reproducible and isolated foundation from which the MVP-0A vertical slice can be built and verified consistently across clean checkouts.

## Requirements

### Requirement: Repository foundation is reproducible

The repository SHALL provide the declared backend, frontend, and infrastructure roots together with dependency manifests and lockfiles that can be inspected and used without relying on undeclared local files.

#### Scenario: Clean checkout exposes the foundation

- **WHEN** a developer checks out the repository without generated application files
- **THEN** the expected foundation directories, manifests, lockfiles, and environment template are present and contain no secrets

### Requirement: Foundation checks are container-oriented

The repository SHALL provide a documented Compose-based entry point and deterministic quality/test commands for validating the foundation without requiring a developer-machine-only runtime installation.

#### Scenario: Foundation smoke check succeeds

- **WHEN** the documented foundation check is run from a clean checkout with the declared tooling available
- **THEN** configuration parsing, manifest presence, and scaffold checks complete successfully with a non-zero exit on failure

### Requirement: Foundation does not expose unfinished services

The A0 foundation SHALL not expose an unauthenticated business API, database, broker, or unfinished application endpoint as a usable runtime service.

#### Scenario: Unfinished runtime remains closed

- **WHEN** the A0 Compose configuration is inspected or started
- **THEN** it contains only foundation services and does not publish an unauthenticated business endpoint or infrastructure port for external use
