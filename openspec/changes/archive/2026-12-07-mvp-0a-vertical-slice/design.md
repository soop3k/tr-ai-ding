# Design

## Context

The repository contains approved MVP-0 specifications but no tracked application source. MVP-0A is the required first increment and must remain reusable for MVP-0B. The implementation must preserve the approved Clean Architecture, transactional messaging, Python-only CrewAI Flow, REST-only browser boundary, and Docker Compose runtime.

## Goals / Non-Goals

**Goals:**

- Deliver one executable end-to-end diagnostic slice from browser to durable result.
- Keep reusable behavior in production modules with explicit ports and adapters.
- Exercise real PostgreSQL and Kafka boundaries, with isolated infrastructure checks.
- Make the request traceable across HTTP, messaging, worker, and Flow.

**Non-Goals:**

- No market data, trading actions, LLM calls, user profiles, or later MVP screens.
- No Redis, Celery, DLQ, scheduler, full recovery UI, long-term retention, or remote deployment.
- No exactly-once guarantee for external effects; the diagnostic effect is deterministic and idempotent.

## Decisions

1. **Build MVP-0A before MVP-0B.** The stage boundary and mandatory Agent Framework Review are authoritative; later foundation work cannot start from an unverified slice.
2. **Use a modular Django monolith with ports for persistence, messaging, tracing, and orchestration.** This keeps domain/application code testable while allowing Django, Kafka, and CrewAI adapters to be replaced or exercised independently.
3. **Use PostgreSQL as the source of truth for jobs, attempts, outbox, and inbox.** Job creation and outbox insertion share one transaction; the publisher only sends committed records.
4. **Use a deterministic SHA-256 Flow step.** It proves real CrewAI Flow execution without requiring model credentials and gives the UI a stable, testable result.
5. **Use a single Compose network with the proxy as the browser boundary.** The browser talks only to the proxied DRF routes; internal service ports remain for isolated development checks.
6. **Generate lockfiles with pip/npm tooling.** Version selection is recorded only after the PoC compatibility checks, rather than inventing unsupported versions in documentation.

## Risks / Trade-offs

- **CrewAI/FastStream compatibility may fail the PoC.** → Run the required POC04 and messaging checks before depending on those adapters; stop and report alternatives if compatibility fails.
- **Kafka startup is slower and resource-heavy on a 12 GB VPS.** → Use a minimal KRaft configuration and bounded Compose health/readiness checks.
- **Retries can race with stale workers.** → Persist attempt fencing tokens and require the token on result writes.
- **Browser tests can accidentally use mocks.** → Route the E2E stack through the real proxy and API, and assert the returned deterministic result.

## Migration Plan

1. Build and verify the Compose stack from a clean checkout.
2. Run migrations and start the API, publisher, worker, proxy, and Jaeger.
3. Exercise the browser flow and collect unit/integration/BDD/E2E and trace evidence.
4. Roll back by stopping the Compose stack; no existing application data migration is required on the clean baseline.

## Open Questions

The deployment domain, DNS, VPS capacity details, and remote credentials remain deferred operational inputs and do not change the MVP-0A application contract.
