# tr[A]d[I]ng — Target Architecture

## System overview

```mermaid
flowchart TB
    subgraph Client["Client"]
        React["React / TypeScript<br/>Browser runtime"]
    end
    subgraph Access["HTTP access"]
        Proxy["Nginx<br/>Reverse proxy"]
        Static["Static frontend<br/>HTML / JS / CSS"]
        API["Django REST API"]
    end
    subgraph Messaging["Reliable asynchronous execution"]
        Scheduler["APScheduler"]
        Outbox["Outbox publisher"]
        Kafka["Kafka"]
        Worker["FastStream workers"]
    end
    subgraph Workflows["Business and task execution"]
        Flow["CrewAI Flows"]
        Python["Python steps<br/>Data / indicators / risk / validation"]
        Crew["CrewAI Crews<br/>AI interpretation"]
        Router["LLM router"]
    end
    DB[("PostgreSQL<br/>Domain data / Jobs / Outbox / Inbox")]
    Providers["External data and LLM providers"]

    React -->|HTTPS requests| Proxy
    Proxy -->|Static assets| Static
    Proxy -->|Forward REST| API
    API -->|Use cases| DB
    Scheduler -->|Schedule jobs| DB
    DB -->|Pending messages| Outbox
    Outbox --> Kafka
    Kafka --> Worker
    Worker --> Flow
    Flow --> Python
    Flow --> Crew
    Crew --> Router
    Python -->|Data adapters| Providers
    Router --> Providers
    Flow -->|Results and step history| DB

    classDef client fill:#e0e7ff,stroke:#6366f1,color:#172554
    classDef transport fill:#e2e8f0,stroke:#64748b,color:#0f172a
    classDef flow fill:#ede9fe,stroke:#8b5cf6,color:#3b0764
    classDef data fill:#dcfce7,stroke:#16a34a,color:#14532d
    class React,Static,API client
    class Proxy,Scheduler,Outbox,Kafka,Worker transport
    class Flow,Python,Crew,Router flow
    class DB data
```

React initiates API requests; Nginx only forwards them. The static frontend does not execute business logic. Every application job received by a worker enters CrewAI Flow, including single-step technical jobs and Python-only jobs. The messaging infrastructure delivers jobs; it does not orchestrate their business steps.

## Execution and monitoring

```mermaid
flowchart LR
    W["FastStream worker"] --> F["CrewAI Flow"]
    F --> P["Python step"]
    F --> C["AI Crew"]
    F --> V["Python validation"]
    F --> R["Job Registry"]
    R --> D[("PostgreSQL")]
    F -. "Step telemetry" .-> O["OpenTelemetry"]
    W -. "Trace" .-> O
    O --> J["Jaeger"]
    O --> L["Loki"]
    M["Prometheus"] -->|Scrape metrics| O
    G["Grafana"] --> M
    G --> L
    K["Kafbat UI"] --> B["Kafka"]
```

Job Registry stores durable execution evidence. OpenTelemetry correlates Python and AI steps with the job and message traces. The monitoring UI reads job and step data through the REST API.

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

## Workflow orchestration

All application jobs and workflows use CrewAI Flows as the common orchestration mechanism, including single-step technical tasks and entirely deterministic workflows. Flow steps invoke independent Python application services/use cases directly, without LLM calls for deterministic work. Crews and LLM agents are used only for tasks requiring AI interpretation. There is no direct worker-to-task execution bypass. Application technical jobs (including diagnostics and scheduled maintenance jobs) also use Flows. Infrastructure primitives such as message delivery, atomic inbox/outbox persistence, lease enforcement, scheduler triggers and synchronous HTTP health probes remain infrastructure, not independent orchestrated jobs. No requirement to wrap each Python function in a CrewAI Agent or Tool.

Flows coordinate steps, typed state and conditional routing; business rules remain in pure domain/application code, with framework-specific orchestration behind an adapter. FastStream invokes the appropriate workflow from an asynchronous command. The Job Registry and PostgreSQL remain authoritative for durable execution state, attempt history and recovery. Flow state is not a second authoritative job registry. Do not hold database transactions across network calls, flow execution or LLM calls. Retry/recovery must respect inbox deduplication, job attempt fencing and idempotent side effects. External LLM calls are not guaranteed exactly-once.

Unified monitoring covers Python and AI steps in the same run: step identifier, type, status, timing, dependencies, attempt, error, result reference and trace correlation. Model/token/cost fields apply only to AI calls; Python steps do not consume LLM tokens. Use Job Registry and OpenTelemetry with a common flow/run correlation; exact persistence schema, UI/API contracts and instrumentation are subject to detailed design. Do not log secrets or private reasoning.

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
| CrewAI Flows | Common orchestration of all application jobs, including single-step technical and Python-only workflows. |
| CrewAI Crews | Interpret evidence, market context, competing arguments, recommendations, position reviews and post-trade analysis using AI only where required. |
| LLM router | Configurable provider/model selection, typed requests/results, cost and latency tracking. Concrete implementation and provider selection remain to be approved. |
| Risk and portfolio | Deterministic sizing, SL/TP, risk validation, executions, fees, P&L and state transitions. AI proposals never bypass validation. |
| Historical intelligence | Retrieve comparable cases using semantic and numeric evidence without future-information leakage. Keep outcomes distinct from predecision evidence. |
| Real trading | Manual record of actual positions and executions; no automatic real-market order submission. |

