# tr[A]d[I]ng

## Project Overview

tr[A]d[I]ng is an AI-powered trading intelligence platform designed to support short-term investment decisions through market data analysis, technical indicators, economic events, historical patterns and multi-agent AI recommendations.

The platform provides decision support, portfolio monitoring, risk management and recommendation tracking. It does not automatically execute real-market orders.

## Core Capabilities

- Market data collection and processing.
- Technical analysis and configurable analysis plugins.
- Market screening and watchlist management.
- AI-powered trading recommendations.
- Macroeconomic and news impact analysis.
- Paper and real portfolio tracking.
- Position monitoring and exit recommendations.
- Risk management and position sizing.
- Historical intelligence and semantic memory.
- Strategy performance evaluation.

## Technology Stack

| Area | Technology |
|---|---|
| Backend | Python, Django, Django REST Framework |
| Architecture | Modular Monolith, Clean Architecture |
| Frontend | React, TypeScript, Vite |
| Database | PostgreSQL, pgvector |
| Messaging | Apache Kafka |
| Workers | FastStream, AsyncIO |
| Scheduling | APScheduler |
| Business workflow orchestration | CrewAI Flows (Python and AI steps) |
| AI tasks | CrewAI Crews |
| Deployment | Docker Compose, Nginx |
| Observability | OpenTelemetry, Jaeger, Prometheus, Grafana, Loki |
| Testing | pytest, Testcontainers, BDD, Playwright |

## Repository Structure

```text
traiding/
├── backend/
├── frontend/
├── infrastructure/
├── specification/
├── openspec/
├── execution/
├── .agents/
│   ├── skills/
│   ├── PROJECT_CONTEXT.md
│   └── scripts/
├── .codex/
│   ├── config.toml
│   └── agents/              # OMX-managed roles when installed locally
├── AGENTS.md
├── README.md
├── compose.yml
└── .env.example
```

The structure represents the target repository organization. Individual components may be introduced incrementally.

### Application

| Path | Description |
|---|---|
| `backend/` | Backend application, business domains, application services, REST API, asynchronous workers and infrastructure adapters. |
| `frontend/` | React application, UI screens, reusable components, design system and backend API integration. |
| `infrastructure/` | Infrastructure configuration, reverse proxy, messaging and observability tools. |
| `compose.yml` | Docker Compose service definitions, networking and persistent storage configuration. |
| `.env.example` | Environment configuration template without sensitive values. |

### Product Documentation and Specifications

| Path | Description |
|---|---|
| `specification/` | Authoritative product documentation, functional and non-functional requirements, architecture, approved decisions, database models, API contracts, UI specifications, acceptance criteria and implementation roadmap. |
| `openspec/` | Specifications of individual implementation changes, including proposals, technical designs, requirements and implementation tasks. |
| `execution/` | Implementation plans, task assignments, execution progress, agent reports, test results and code reviews. |

### Development Tooling

| Path | Description |
|---|---|
| `.codex/` | Native Codex configuration; native roles supplied by installed OMX, no custom project agent catalog. |
| `.agents/` | OMX integration, reusable skills, project context and setup. |
| `.agents/skills/` | Native reusable agent skills. |
| `.agents/scripts/` | One-time OMX setup and optional read-only OpenSpec handoff helper. |
| `AGENTS.md` | Project policies and integration entrypoint. |
| `.agents/PROJECT_CONTEXT.md` | Project-specific execution paths, commands and environment constraints; product architecture and quality requirements are defined in the specification. |

## System Architecture

See the [target architecture overview](specification/ARCHITECTURE.md) for the component diagram, responsibility boundaries, communication patterns, data flow. The [approved product specification](specification/README.md) governs implementation scope and takes precedence over this overview.

## Architecture Principles

- Modular Monolith with Clean Architecture.
- Strict domain ownership and explicit module boundaries.
- Separation of domain, application, infrastructure and presentation layers.
- Dependency inversion through Ports and Adapters.
- Manual dependency injection.
- PostgreSQL as the authoritative data store.
- Synchronous communication through explicit module interfaces.
- Asynchronous communication through Kafka Commands and Events.
- Transactional Outbox and Inbox for reliable messaging.
- REST-only frontend communication.
- OpenAPI-generated frontend API contracts.
- Configurable and replaceable external service adapters.
- Unified orchestration of all application jobs through CrewAI Flows, including single-step technical tasks and deterministic Python-only workflows.
- Centralized observability with unified Python and AI step monitoring.
- Automated testing and independent code review.

## Sources of Truth

Each documentation area has a clearly defined responsibility.

| Document | Responsibility |
|---|---|
| `README.md` | Project overview and repository navigation. |
| `specification/` | Approved product requirements and architecture. |
| `openspec/` | Approved implementation change specifications. |
| `.agents/PROJECT_CONTEXT.md` | Project-specific execution configuration; see specification/ for product rules. |
| `AGENTS.md` | General development and orchestration rules. |
| `execution/` | Actual implementation progress and verification evidence. |

Implementation must follow approved specifications. Conflicts between specifications, implementation plans and existing code must be identified and resolved explicitly.

## Documentation Guide

| Topic | Location |
|---|---|
| Product requirements | `specification/` |
| Product roadmap | `specification/` |
| System architecture | [Architecture overview](specification/ARCHITECTURE.md) |
| Database models | `specification/` |
| REST API contracts | `specification/` |
| Kafka message contracts | `specification/` |
| UI screens and user actions | `specification/` |
| Testing and acceptance criteria | `specification/` |
| Implementation changes | `openspec/` |
| Implementation progress | `execution/` |
| Engineering configuration | `.agents/PROJECT_CONTEXT.md` |
| Development tooling | `.agents/README.md` |
| OMX / OpenSpec integration | `.agents/skills/openspec-omx/SKILL.md` |

## Running the Application

The target application runtime is Docker Compose.

Once the required application components and environment configuration are available, start the application using:

```bash
docker compose up -d --build
```

Detailed environment configuration, deployment and operational instructions are maintained in the project specifications.

The application is being rebuilt from a clean implementation baseline. Existing Taskfile definitions are target commands; they become runnable as the corresponding application services are implemented. Use native package managers and standard Docker checks; no bespoke dependency or scaffold validator.

## Development

Development uses native OMX for interview, planning, coordination and review, with actual OMX Team workers for implementation. Reviewed planning output is materialized in OpenSpec before user approval; existing approved changes resume without replanning. Use reusable skills, proportional verification and independent review, and deliver a working increment. Product acceptance remains authoritative.

Development tooling installation and configuration are documented separately in [.agents/README.md](.agents/README.md).

See [.agents/OMX_EXPERIMENT.md](.agents/OMX_EXPERIMENT.md) for the OMX runbook. The former custom workflow is retired.
