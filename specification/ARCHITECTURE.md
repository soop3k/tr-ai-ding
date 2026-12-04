# tr[A]d[I]ng — Target Architecture

## Status and authority

This document consolidates the initial architectural agreements and the subsequently approved foundation design into a single system-level overview. It is not a new scope approval or a claim that the system is implemented. The [approved foundation decisions](mvp-0/DECISIONS.md), [detailed foundation architecture](mvp-0/ARCHITECTURE.md) and [specification index](README.md) govern delivery. Subsequent functionality is target direction only until its detailed requirements are approved. The [historical draft](ARCHITECTURE_DRAFT.md) is retained for traceability and does not override approved decisions.

## System context and target components

```mermaid
flowchart TD
    User[User browser] -->|HTTPS| Nginx[Nginx TLS and Basic Auth]
    Nginx --> UI[React / TypeScript / Vite]
    UI -->|REST JSON / polling| Nginx
    Nginx --> API[Django REST Framework API]
    API -->|Use cases / Unit of Work| DB[(PostgreSQL)]
    DB --> OP[Transactional outbox publisher]
    OP -->|Commands and events| Kafka[Kafka KRaft]
    Kafka --> W[FastStream domain workers]
    W -->|Inbox / jobs / domain transactions| DB
    S[APScheduler - target] -->|Scheduled use cases| W
    W --> Data[Market data and news adapters]
    W --> TA[Deterministic Python analysis and risk]
    W --> Crew[CrewAI - target]
    Crew --> Router[LLM router interface]
    Router --> Provider[Configured model providers]
    W --> Memory[Historical retrieval - target]
    Memory --> DB
    API -. OTLP .-> Telemetry[OpenTelemetry Collector]
    OP -. OTLP .-> Telemetry
    W -. OTLP .-> Telemetry
    Telemetry --> J[Jaeger]
    Telemetry --> L[Loki]
    P[Prometheus] -->|Scrape metrics| Telemetry
    G[Grafana] --> P
    G --> L
    KUI[Kafbat UI] --> Kafka
    Nginx --> G
    Nginx --> J
    Nginx --> KUI
```

Arrows show logical interactions, not deployment readiness or fixed transport implementation for future modules. Scheduled work must enter approved use cases and reliable asynchronous contracts; the diagram does not require the scheduler to invoke a worker directly. The browser never accesses Kafka, PostgreSQL, LLM providers or domain workers directly.

## Architectural style

- Monorepo, modular monolith using Python, Django and Django REST Framework; React/TypeScript frontend.
- Separate API, domain worker, outbox publisher and maintenance processes using a shared backend image. Scheduling and AI services are target capabilities introduced only with their approved scope.
- Clean Architecture and Ports & Adapters. Domain entities, value objects and invariants remain pure Python. Application use cases depend on ports. Infrastructure implements ports using Django ORM, messaging and external adapters. Presentation maps REST requests/responses. Explicit public contracts establish inter-module boundaries.
- Manual dependency injection at each entrypoint composition root; Unit of Work wraps atomic persistence. No cross-domain ORM access. Shared infrastructure must not depend on domain modules.
- One authoritative PostgreSQL database with domain-owned tables and explicit contracts. Vector retrieval via pgvector is a target capability, not a foundation dependency.

## Asynchronous execution and reliability

1. A REST request invokes an application use case; asynchronous operations persist the job and outbox command atomically, then return HTTP 202 and job ID.
2. The publisher reads pending outbox entries, publishes to Kafka and records acknowledgement. Broker failure must not lose pending commands.
3. FastStream workers consume commands; inbox deduplication and business result are committed in one database transaction before acknowledging the corresponding Kafka offset. Preserve offset ordering and use an explicit concurrency policy.
4. External I/O and LLM calls must not hold ORM transactions open. Use safe synchronous ORM transaction boundaries from AsyncIO.
5. The Job Registry exposes status, execution attempts, heartbeat, results and errors through REST. Frontend polls adaptively. Manual recovery of interrupted jobs must not silently replay completed work.
6. Commands/events use versioned JSON/Pydantic contracts and correlation/causation identifiers. W3C trace context propagates through HTTP and Kafka headers. Delivery is at-least-once; no blanket exactly-once claim.
7. The foundation uses simple retry and terminal failure without a DLQ. Outbox library, worker concurrency/offset semantics and trace propagation are subject to mandatory PoCs; do not silently substitute components after failure.

See [messaging contracts](mvp-0/KAFKA_EVENTS.md), [REST API](mvp-0/REST_API.md), [database](mvp-0/DATABASE.md) and [PoCs](mvp-0/POC.md).

## Business computation and AI boundaries

| Capability | Responsibility |
|---|---|
| Market data adapters | Retrieve and normalize external market data through replaceable ports; provider choice remains open. |
| Technical analysis | Deterministic Python plugins compute indicators, signals, patterns and strategy conditions. |
| Screening | Python filters and ranks candidates before selective AI analysis. |
| CrewAI | Interpret evidence, market context, competing arguments, recommendations, position reviews and post-trade analysis. |
| LLM router | Configurable provider/model selection, typed requests/results, cost and latency tracking. Concrete implementation and provider selection remain to be approved. |
| Risk and portfolio | Deterministic sizing, SL/TP, risk validation, executions, fees, P&L and state transitions. AI proposals never bypass validation. |
| Historical intelligence | Retrieve comparable cases using semantic and numeric evidence without future-information leakage. Keep outcomes distinct from predecision evidence. |
| Real trading | Manual record of actual positions and executions; no automatic real-market order submission. |

## Deployment, security and operations

- One VPS, Docker Compose, persistent named volumes; application dependencies run in containers. Nginx terminates HTTPS and applies Basic Auth; same-origin REST UI, protected operational interfaces, no public database or broker ports.
- OpenTelemetry, Jaeger, Prometheus, Loki, Grafana and Kafbat UI. Seven-day technical telemetry retention in the approved foundation; redact secrets. Trace correlation across API, publisher and workers. Operational jobs and business records have their own retention policies.
- Environment/YAML/database configuration; secrets outside Git. Manual deployment and explicit authorization; no automatic deployment by development agents.
- Reproducible local checks, unit and integration tests, Testcontainers, BDD and E2E; exact gates and thresholds are defined in the applicable approved specification.

## Open decisions and validation

The actual provider/model choices, detailed later-domain contracts, capacity measurements, backup design and integration-library compatibility require further validation. No target component should be treated as already available or approved for immediate implementation. Refer to [approved decisions](mvp-0/DECISIONS.md), [testing](mvp-0/TESTING.md), [security](mvp-0/SECURITY.md), and [operational runbook](mvp-0/RUNBOOK.md).

Development agents, Codex and OpenSpec are development tooling, not part of the production runtime. Their setup is documented in [the agent framework](../.agents/README.md).
