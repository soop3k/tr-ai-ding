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
│   └── skills/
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
| `execution/` | Historical progress, acceptance and verification evidence. |

### Development Tooling

| Path | Description |
|---|---|
| `.codex/` | Native Codex configuration; native roles supplied by installed OMX, no custom project agent catalog. |
| `.agents/skills/` | OpenSpec integration and reusable technology/UI skills. |
| `AGENTS.md` | Project policies and integration entrypoint. |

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
| `AGENTS.md` | Project engineering, environment and delivery rules. |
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
| Engineering configuration | `AGENTS.md` |
| Development tooling | Native OMX setup below |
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

For new changes or resume, invoke `$openspec-omx` with the requested MVP/feature. See [integration skill](.agents/skills/openspec-omx/SKILL.md) and [project rules](AGENTS.md).

## Native development tooling

### Existing installation

Do not reinstall tools for normal upgrades. Preserve active worker results and local modifications, update the intended checkout safely, and start a fresh OMX session to load changed project guidance. Native roles and installed skills must not be deleted.

### Initial setup (only if needed)

Use an isolated clean checkout outside an active Codex session. Inspect upstream packages and selected skill sources before installing. Use the installed versions' supported commands; review all generated changes, especially AGENTS.md and .codex config. Never weaken security settings, use force flags, publish credentials or overwrite user changes.

```bash
# Install OMX only if it is missing; Codex and OpenSpec must also be installed.
npm install -g oh-my-codex
omx setup --scope project --merge-agents
# Initialize OpenSpec only if the project does not already have openspec/.
# openspec init --tools codex
omx doctor
openspec list --json
```

Install selected reusable upstream skills only when missing, after reviewing their source:
```bash
npx skills add vercel-labs/agent-skills --agent codex --skill vercel-react-best-practices --skill vercel-composition-patterns --copy --yes
npx skills add wshobson/agents --agent codex --skill python-code-style --skill python-type-safety --skill python-project-structure --skill python-design-patterns --skill async-python-patterns --skill python-testing-patterns --skill architecture-patterns --skill typescript-advanced-types --copy --yes
npx skills add ahmetcdincer/django-skills --agent codex --skill django-best-practices --copy --yes
```

Keep full upstream skill folders and existing local technology/UI skills. Workers select applicable skills; no custom agent catalog. Review git diff and generated files; leave native OMX instructions intact.

### Runtime smoke test
```bash
omx doctor
openspec list --json
OMX_AUTO_UPDATE=0 omx
```
In a new session verify skill discovery and the installed native roles. Use a small authorized real feature in an isolated worktree. Confirm:
- Existing requirements inform native interview; there is no second interview or independent planning pass.
- Native plan/review artifacts remain intact; OpenSpec proposal, design, tasks and capability deltas match the reviewed plan. Stop at QG-1 until explicitly approved.
- Actual OMX Team workers implement, leader does not edit application code; normal default up to three workers on the VPS, maximum six only within resource and runtime limits. Observe native status/HUD and verify actual skill use.
- Independent review and required tests produce actual evidence; resume does not reopen approved work or mark unverified tasks complete.
- Final acceptance triggers native OpenSpec sync/archive and one PR; no automatic merge.

The trial has no live secrets or database by default. Follow AGENTS.md and tasks/README.md for the single-stack Docker guard; never stop unrelated services or run destructive tests against development data. Do not modify native tool skills or configuration to simulate a successful smoke test. Report actual version or runtime incompatibilities.

Upstream references: https://github.com/Yeachan-Heo/oh-my-codex ; https://github.com/Fission-AI/OpenSpec ; https://github.com/vercel-labs/skills
