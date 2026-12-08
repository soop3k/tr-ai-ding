---
name: asyncio
description: "Implement asynchronous Python IO, concurrency, timeout, cancellation and retry."
---
# asyncio

Respect actual event-loop ownership. Await nonblocking IO; use the existing supported sync bridge for synchronous Django transactions with correct thread ownership. Bound concurrency and timeouts using existing configuration. Propagate cancellation and clean up resources; avoid untracked tasks. Retry only classified transient failures within approved budgets; preserve fencing and attempt identity. Use existing lifecycle and primitives, no additional framework.

Follow AGENTS.md, the approved product scope and existing repository conventions. This skill adds no gates, mandatory scenarios, dependencies or architecture changes.
