# Proposal

## Why

The repository currently has only the hardened A0 foundation check. MVP-0A cannot execute or validate its required diagnostic vertical slice until the runtime substrate provides isolated PostgreSQL, Kafka, Django/DRF bootstrap, migrations/readiness, and a protected ingress boundary.

## What Changes

- Add the first runnable MVP-0A Compose runtime services for PostgreSQL, Kafka, backend bootstrap, and protected ingress.
- Add Django project bootstrap with a readiness contract and migration gate, without implementing job behavior yet.
- Add isolated persistent service storage and health/readiness probes without publishing database, Kafka, or backend ports directly.
- Add BDD/contract checks for startup, migration failure, service isolation, and readiness behavior.
- Preserve the existing foundation-check service and all A0 artifacts.

## Capabilities

### New Capabilities

- `runtime-substrate`: isolated MVP-0A runtime services with migration-gated readiness and protected ingress.

### Modified Capabilities

None.

## Impact

This changes `compose.yml`, adds backend bootstrap/configuration and runtime Docker/infrastructure files, and extends the Docker-only dependency/runtime lock workflow. It establishes service names and health contracts consumed by later Outbox, worker, REST, UI, and observability changes. It does not expose a business API or implement jobs.
