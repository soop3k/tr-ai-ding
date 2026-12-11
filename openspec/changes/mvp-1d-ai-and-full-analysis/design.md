# Design — MVP-1D

## Context

The accepted 1C slice already owns immutable snapshots and deterministic results in `backend/technical_analysis`, exposes analysis configuration/run/snapshot reads, and dispatches `RunTechnicalAnalysis` through the existing Job Registry, FastStream worker and native CrewAI Flow. The runtime lock contains CrewAI and Pydantic but not LiteLLM. Add behavior at those boundaries rather than rewriting the technical path.

## Goals / Non-Goals

**Goals:** Keep jobs and billing durable, reuse exact inputs and existing result/navigation contracts, and verify that no CrewAI model call escapes accounting.
**Non-goals:** A second job or workflow engine, LLM proxy, per-step Kafka topics, or the 1E dashboard and expanded recovery/retention work.

## Decisions

1. **Compose through existing execution and data ports.** Extend the analysis command routing with typed `RunAIAnalysis` and `RunFullAnalysis`; use the existing envelope, fenced registry checkpoints, retry/cancel APIs, outbox/inbox and DLQ path for invalid commands. If a separate analysis consumer is introduced, preserve shared or partitioned global provider limits and add its required poison-message DLQ before use. AI-only reuses a completed same-instrument technical run and captured inputs, freezing any additional normalized evidence before sending it. Full analysis acquires missing compatible candles and available quote/fundamentals via market-data ports, freezes exact observations once, then calls the 1C calculation service. No cross-domain ORM in new orchestration, duplicate imports, transactions spanning external I/O, or rewritten 1C snapshots.
2. **Native Flow, registry checkpoints.** Load versioned native CrewAI agents/tasks YAML for technical, fundamental, and synthesis roles. Use distinct per-role checkpoints and a Flow join for synthesis; required upstream failure never produces partial success. An allowed explicit subset remains labeled as such. Workers persist evidence/config and validate bounded Pydantic outputs and reference membership before publishing results. Fence state/result effects; retry only failed and dependent steps and reuse successful checkpoints. Treat model payloads/evidence as untrusted data and give agents no direct broker, storage, market execution or arbitrary tool access.
3. **One model dispatch boundary.** Use an application port over the LiteLLM Python library and verify the installed CrewAI integration uses it for all calls, including any tool, retry, or fallback path. Disable implicit model calls, blind internal retries and unnecessary tools; fail closed if a path cannot be accounted for. Resolve route as allowed per-run override > role+task > task > role > global; resolve against validated versioned YAML with explicit bounded fallback. Startup validates route, parameters and pricing; provider credentials come from environment only. Zero daily/monthly limits and no enabled priced route by default. Configuration reads and snapshots expose versions and safe public settings only; no specific provider, model or price is assumed.
4. **Account before leaving the process.** Use durable invocation identity and a PostgreSQL transaction locking the UTC day and month buckets in a fixed order; verify spend plus held amounts and commit the reservation for both before dispatch. Each bounded retry or fallback is a distinct invocation, checked against both budgets. Settle idempotently against the original reserved buckets using known provider usage and versioned decimal pricing; retain uncertain capacity after ambiguous timeout/crash and release only verified unspent amounts. Avoid duplicate dispatch on command replay; do not promise exactly-once billing after ambiguous provider outcomes. Keep sanitized optional payloads separately expirable (30-day default); retain validated results, audit references and usage/cost under the product retention policy.
5. **Additive REST and UI.** Extend configuration and run/snapshot reads, add the AI-only and full analysis start endpoints and scoped budget/usage reads under the approved namespaces. Keep current HTTP idempotency, Problem Details, paging and REST polling. UI-16 shows job references, findings and their evidence, limitations and spent/reserved/unknown cost without conflating budget rejection with Python availability. Bound the acceptance UI to the run form, result/details and basic budget visibility; expanded override UX and dashboards stay in 1E.

## Risks / Trade-offs

- Framework-internal calls can escape budgeting → prove the installed-version adapter path early with an instrumented provider transport, and do not enable paid routes until every actual attempt passes the reservation boundary.
- A provider can report incomplete usage or charge after a timeout → keep uncertainty visible and budget capacity reserved rather than treating it as free or repeating completed work.
- Missing or stale data can make reports misleading → preserve source provenance and missing-field flags; reject unavailable evidence references and never imply facts unsupported by captured inputs.

## Migration Plan

Add owned migrations and backward-compatible API/message discriminators; keep previous workers, snapshots, and Python-only behavior compatible. Adopt on the authorized isolated stack with LLM routes disabled. Enable a live route only after scoped integration evidence and separate bounded spending approval. Disable new starts/routes to roll back behavior without deleting stored evidence or outstanding accounting.
