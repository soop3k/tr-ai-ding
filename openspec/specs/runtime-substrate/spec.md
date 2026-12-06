# runtime-substrate Specification

## Purpose

Provides a reproducible, isolated runtime substrate in which later MVP-0 application services can run migrations, communicate through PostgreSQL and Kafka, and be reached only through the protected ingress boundary.

## Requirements

### Requirement: Compose starts an isolated runtime substrate

The system SHALL define one Compose runtime whose application services communicate over an internal network, persist required state in named volumes, and publish only the protected ingress port(s).

#### Scenario: Clean runtime startup

- **WHEN** an operator starts the stack from a clean checkout with the documented environment template
- **THEN** PostgreSQL, Kafka, backend, and ingress services start with their declared health checks and no database, broker, or backend host port is exposed

#### Scenario: Persistent restart

- **WHEN** the stack is restarted without removing named volumes
- **THEN** the database and broker retain their runtime state and the backend can become ready again

### Requirement: Backend readiness is migration-gated

The backend SHALL expose internal liveness and readiness checks, and readiness SHALL remain unavailable until the database connection and required migrations succeed.

#### Scenario: Successful migration readiness

- **WHEN** the database is available and the startup migration command succeeds
- **THEN** the backend readiness check reports ready and the ingress can route only the explicitly configured bootstrap endpoints

#### Scenario: Migration failure blocks readiness

- **WHEN** a required migration fails during startup
- **THEN** backend readiness remains unavailable and dependent worker/application services do not report ready

### Requirement: Runtime dependencies are reproducible

The runtime SHALL install dependencies only from repository-controlled, version-pinned manifests and lockfiles, and the Compose configuration SHALL use explicit image versions or digests.

#### Scenario: Dependency drift is rejected

- **WHEN** a lockfile, manifest, or runtime image reference is missing, mutable, or inconsistent with the repository contract
- **THEN** the foundation/runtime validation fails before the stack is accepted

### Requirement: Ingress is the only public application boundary

The runtime SHALL route browser traffic through a protected ingress boundary and SHALL not expose direct host access to PostgreSQL, Kafka, OTLP, metrics, or backend internal ports.

#### Scenario: Direct internal access is unavailable

- **WHEN** an external client attempts to connect to a database, broker, telemetry, metrics, or backend internal port
- **THEN** no host-published port accepts that connection
