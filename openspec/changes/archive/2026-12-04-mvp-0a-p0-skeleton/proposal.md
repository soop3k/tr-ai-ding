# Proposal

## Why

MVP-0A has no executable application scaffold yet. A reproducible, containerized foundation is required before the later database, messaging, worker, API, UI, and observability slices can be implemented or tested safely.

## What Changes

- Establish the target monorepo directories for backend, frontend, and infrastructure.
- Add pinned dependency manifests/lockfiles and an environment variable template without secrets.
- Add a minimal Docker Compose skeleton and container build contexts for the application tooling.
- Add repeatable local quality/test runner entry points and a smoke check for the empty scaffold.
- Preserve the existing specification, agent framework, and OpenSpec configuration.

## Capabilities

### New Capabilities

- `runtime-foundation`: Provides a reproducible, container-oriented project foundation and deterministic quality checks for subsequent MVP-0A slices.

### Modified Capabilities

- None.

## Impact

This changes repository scaffolding, Docker/Compose configuration, Python and TypeScript dependency manifests, environment documentation, and developer test/lint entry points. It introduces no runtime business API, persistent schema, Kafka topic, external network exposure, or production secret.
