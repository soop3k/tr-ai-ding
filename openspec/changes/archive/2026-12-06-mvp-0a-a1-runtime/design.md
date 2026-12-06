# Design

## Context

The current checkout contains only the hardened A0 foundation service. The stage-A specification requires a real runtime before Outbox, Kafka worker, CrewAI Flow, REST, UI, and Jaeger work can be integrated. This package is intentionally limited to runtime substrate behavior.

## Goals / Non-Goals

**Goals:**

- Establish reproducible Compose service boundaries, persistence, health checks, and migration-gated backend readiness.
- Preserve internal-only access for databases, brokers, telemetry, and backend services.
- Keep the foundation-check service and its validation contract intact.

**Non-Goals:**

- Job registry, Outbox/Inbox, Kafka commands, CrewAI Flow, business REST endpoints, frontend screens, or full telemetry.
- Final TLS certificate provisioning or remote deployment; those are completed in later 0A/0B packages.

## Decisions

- Use one Compose file and named internal networks/volumes so the runtime matches the product deployment model and can be tested in isolation.
- Keep backend startup migration-gated and expose separate liveness/readiness probes; this prevents workers or ingress from treating an unmigrated database as usable.
- Add only dependency groups needed by bootstrap/runtime. Kafka, Outbox, FastStream, CrewAI, and telemetry versions remain separate PoC-gated changes rather than being silently bundled here.
- Reuse the existing digest-pinning and non-root container hardening patterns from A0; do not weaken the foundation service.
- Treat host-port absence as a contract checked from rendered Compose configuration and runtime smoke tests.

## Risks / Trade-offs

- The chosen PostgreSQL/Kafka image and bootstrap details may expose compatibility issues; record them as PoC/runtime evidence before dependent work.
- A minimal ingress skeleton may not yet satisfy final HTTPS/Basic Auth requirements; later packages must harden it before stage acceptance.
- Runtime services increase local resource use; measure startup and baseline memory before adding worker and observability services.

## Migration Plan

Additive only: retain the existing foundation-check service, add runtime services and named volumes, then verify clean startup and migration-failure behavior. Rollback is removal of the new service definitions and bootstrap files without touching A0 artifacts or persistent volumes.
