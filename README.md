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
| Testing | pytest, Testcontainers, BDD, Vitest, Playwright |
| Development task runner | Go Task (Taskfile) |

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
│   ├── workflows/
│   └── scripts/
├── .codex/
│   ├── config.toml
│   └── agents/
├── AGENTS.md
├── README.md
├── Taskfile.yml
├── tasks/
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
| `.codex/` | Native Codex configuration and custom agent definitions. |
| `.agents/` | Tool-independent development framework: documentation, project execution context, workflows and setup scripts. |
| `.agents/skills/` | Native reusable agent skills. |
| `.agents/workflows/` | Development workflows defining requirements analysis, planning, implementation, testing, review and integration processes. |
| `.agents/workflows/shared/` | Reusable subprocesses shared between development workflows. |
| `.agents/workflows/templates/` | Standard templates for task context, implementation plans, results, reviews and progress reports. |
| `.agents/scripts/` | Agent installation, validation and development utility scripts. |
| `AGENTS.md` | General engineering instructions and development agent orchestration rules. |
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
| `.agents/workflows/` | Development processes and quality gates. |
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
| Development workflows | `.agents/workflows/README.md` |

## Running the Application

The target application runtime is Docker Compose.

Once the required application components and environment configuration are available, start the application using:

```bash
docker compose up -d --build
```

Detailed environment configuration, deployment and operational instructions are maintained in the project specifications.

### A0 foundation checks

From the repository root, use Bash, Python 3.12 and Docker Compose v2 to validate the checkout. The host runner calls `python3`, so put Python 3.12 on your `PATH` as `python3`.

```bash
./scripts/check-foundation.sh
./tests/foundation/test_foundation.sh
```

The host runner checks scaffold files and lock consistency, then validates the rendered Compose configuration using `.env.example`. The test script exercises the contract with isolated fixtures. If Make is installed, `make check` and `make test-foundation` run the same scripts.

To validate the baked snapshot, use Docker with a running daemon.

```bash
docker compose build foundation-check
docker compose run --rm -T foundation-check
```

The A0 scope excludes A1 and later packages, including the PostgreSQL, Kafka, Django/DRF, worker, CrewAI, UI, reverse proxy and telemetry runtimes. See the [foundation security boundaries and troubleshooting guide](infrastructure/README.md).

### Dependency locks

- **Python 3.12 on Linux.** Keep `backend/pyproject.toml` and `backend/requirements/base.in` aligned. Regenerate the hashed base and development locks with `pip-compile`. Verify each lock in a fresh virtual environment with `pip install --require-hashes` and `pip check`, then audit the locked dependencies. See the [Python lock generation and audit commands](backend/README.md).
- **Node.js 22.** After editing `frontend/package.json`, run the commands below from `frontend/`. Commit manifest and lock updates together. See the [frontend lock notes](frontend/README.md).

```bash
npm install --package-lock-only --engine-strict --ignore-scripts --include=dev --include=optional --no-audit --no-fund
npm ci --engine-strict --ignore-scripts --include=dev --include=optional
npm ls --all --include=dev --include=optional
npm audit --include=dev --include=optional
```

## Development

Development follows approved product specifications and implementation change documents. Use `task --list-all` to discover backend, frontend, Docker, testing and quality commands. See [task runner integration](tasks/README.md). Application checks require the corresponding container services and package scripts to be implemented.

Development tooling installation and configuration are documented separately in [.agents/README.md](.agents/README.md).

Reusable engineering processes are documented in [.agents/workflows/README.md](.agents/workflows/README.md).
