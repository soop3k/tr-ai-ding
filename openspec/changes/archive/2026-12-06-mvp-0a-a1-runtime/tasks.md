# Tasks

## 1. Runtime contracts and bootstrap

- [x] 1.1 Add Django project bootstrap, environment validation, internal liveness/readiness endpoints, and migration startup behavior; verify unit/contract tests cover success and migration failure.
- [x] 1.2 Add pinned runtime dependency manifests/locks and service Dockerfiles using the existing foundation hardening conventions; verify lock/install and image contract checks pass.
- [x] 1.3 Add PostgreSQL, Kafka, backend, and ingress Compose services with named volumes, internal networks, health checks, and no direct internal host ports; verify rendered Compose policy tests pass.

## 2. Runtime verification

- [x] 2.1 Add isolated startup and restart tests covering database/broker persistence and backend readiness; verify the documented Docker Compose command and migration-failure fixture.
- [x] 2.2 Add runtime evidence and update the change result report with exact revision, commands, outputs, limitations, and deferred 0A dependencies; verify strict OpenSpec validation passes.

## Workflow follow-up

- Complete G1 and separately approve the detailed G2 plan before implementation.
- Run per-task QG-1, independent runtime/integration/security review, and QG-2 on the exact integrated revision.
- Archive only after QG-2 PASS; do not begin dependent PoC/application packages until the runtime milestone is verified.
