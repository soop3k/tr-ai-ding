---
name: clean-architecture
description: "Implement modular monolith boundaries, ports/adapters, use cases, UoW and DI."
---
# clean-architecture

Follow approved module ownership and existing package layout. Keep business logic in domain/application, infrastructure behind ports and transport translation at presentation boundaries. Inject external dependencies and time. Keep durable effects within the appropriate UoW. Reuse shared jobs/outbox/inbox and composition root. Do not invent layers or abstractions without a real use case. Runtime code never belongs in tests.

Follow AGENTS.md, the approved product scope and existing repository conventions. This skill adds no gates, mandatory scenarios, dependencies or architecture changes.
