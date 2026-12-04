# tr[A]d[I]ng — Target Architecture

## Status and authority

This document consolidates the initial architectural agreements and the subsequently approved foundation design into a single system-level overview. It is not a new scope approval or a claim that the system is implemented. The [approved foundation decisions](mvp-0/DECISIONS.md), [detailed foundation architecture](mvp-0/ARCHITECTURE.md) and [specification index](README.md) govern delivery. Subsequent functionality is target direction only until its detailed requirements are approved. The [historical draft](ARCHITECTURE_DRAFT.md) is retained for traceability and does not override approved decisions.

## System context and target components

```mermaid
flowchart TD
    subgraph Browser[User browser]
        UI[React runtime - REST client]
    end
    UI -->|HTTPS GET static assets| Nginx[Nginx TLS and Basic Auth]
    Nginx -->|Static asset routing| Static[Frontend static HTML JS CSS]
    UI -->|Initiates HTTPS REST JSON and polling| Nginx
    Nginx -->|Forwards API requests only| API[Django REST Framework API]
    API -->|Use cases / Unit of Work| DB[(PostgreSQL)]
    DB --> OP[Transactional outbox publisher]
    OP -->|Commands and events| Kafka[Kafka KRaft]
    Kafka --> W[FastStream domain workers]
    W -->|Inbox / jobs / domain transactions| DB
    S[APScheduler - target] -->|Scheduled use cases and outbox| DB
    W -->|Invoke multi-step business workflow| Flow[CrewAI Flow - target]
    Flow --> Data[Market data and news adapters]
    Flow --> TA[Deterministic Python analysis and risk]
    Flow --> Crew[CrewAI Crews - AI tasks only]
    W -->|Simple technical or single-step task| TA
    Flow -->|Step status and results via application services| DB
    Flow -. Step traces .-> Telemetry
    Crew --> Router[LLM router interface]
    Router --> Provider[Configured model providers]
    Flow --> Memory[Historical retrieval - target]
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

Arrows show logical interactions, not deployment readiness or fixed transport implementation for future modules. Scheduled work enters approved use cases and reliable asynchronous contracts, rather than calling a worker directly. React initiates REST requests in the browser; Nginx forwards them, and does not initiate business operations. Static frontend hosting does not call the API. The browser never accesses Kafka, PostgreSQL, LLM providers or domain workers directly.

## Browser communication sequence

```mermaid
sequenceDiagram
    participant B as Browser / React
    participant N as Nginx reverse proxy
    participant F as Static frontend
    participant A as Django REST API
    B->>N: GET /
    N->>F: Forward static request
    F-->>N: HTML JS CSS
    N-->>B: Application files
    Note over B: React starts in browser
    B->>N: GET /api/v1/jobs
    N->>A: Forward authenticated HTTP request
    A-->>N: JSON response
    N-->>B: JSON response
```

## Business workflow orchestration — approved 2026-12-04

All multi-step business processes use CrewAI Flows as the common orchestration mechanism, including entirely deterministic workflows. Flow steps invoke independent Python application services/use cases directly, without LLM calls for deterministic work. Crews and LLM agents are used only for tasks requiring AI interpretation. Single-step tasks may execute directly; technical infrastructure (outbox publisher, inbox, leases, maintenance, health, Kafka transport, scheduler) remains outside CrewAI. No requirement to wrap each Python function in a CrewAI Agent or Tool.

Flows coordinate steps, typed state and conditional routing; business rules remain in pure domain/application code, with framework-specific orchestration behind an adapter. FastStream invokes the appropriate workflow from an asynchronous command. The Job Registry and PostgreSQL remain authoritative for durable execution state, attempt history and recovery. Flow state is not a second authoritative job registry. Do not hold database transactions across network calls, flow execution or LLM calls. Retry/recovery must respect inbox deduplication, job attempt fencing and idempotent side effects. External LLM calls are not guaranteed exactly-once.

Unified monitoring covers Python and AI steps in the same run: step identifier, type, status, timing, dependencies, attempt, error, result reference and trace correlation. Model/token/cost fields apply only to AI calls; Python steps do not consume LLM tokens. Use Job Registry and OpenTelemetry with a common flow/run correlation; exact persistence schema, UI/API contracts and instrumentation are subject to detailed design. Do not log secrets or private reasoning.

Before introducing CrewAI into production workflows, validate integration with FastStream (async execution and cancellation), timeout/retry behavior, state/recovery, durable step evidence and telemetry correlation. Demonstrate a Python-only flow with zero LLM calls and a mixed Python/AI flow with deterministic final validation. These are integration-stage PoC requirements, not additions to the approved technical foundation scope.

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
| CrewAI Flows | Common orchestration of multi-step business workflows, including Python-only workflows. |
| CrewAI Crews | Interpret evidence, market context, competing arguments, recommendations, position reviews and post-trade analysis using AI only where required. |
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
