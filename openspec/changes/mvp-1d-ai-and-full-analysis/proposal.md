# MVP-1D — AI and full instrument analysis

## Why

MVP-1C can produce reproducible technical results, but users cannot run an evidence-backed AI interpretation or a full analysis from UI-16. Add those two paths without bypassing the existing execution platform or allowing unbudgeted model calls.

## What Changes

- Add manual `AI_ANALYSIS` from an existing completed technical run and `FULL_ANALYSIS` from a registered instrument and bounded settings. Full analysis acquires missing compatible data and reuses the 1C deterministic calculation. Both use native CrewAI Flows; YAML defines the technical, fundamental and synthesis agents/tasks.
- Run the technical and fundamental AI interpretations concurrently when both are selected; synthesize only after the required results succeed. Store immutable inputs, effective configuration and validated reports with evidence, provenance and explicit data limitations. Do not generate trading recommendations.
- Route every model attempt through a budgeted LiteLLM Python adapter. Default to no outbound model calls without configuration; enforce global daily and monthly limits and record sanitized usage and costs.
- Extend the existing REST API and Polish UI-16 to start both run types, follow/reopen jobs, and inspect results, evidence, budget and cost outcomes. Preserve Python-only paths and existing API behavior.

## Capabilities

### New Capabilities

- `ai-analysis`: asynchronous AI-only and full analysis, evidence-backed reports and UI-16 result access.
- `llm-execution`: allowlisted model routing, atomic global budget enforcement, and attributable sanitized call usage.

### Modified Capabilities

None. The 1C technical-only and existing diagnostic paths retain their behavior.

## Impact

Reuse the technical-analysis services and stored evidence, market-data ports, shared Job Registry, FastStream/outbox/inbox, and existing proxied REST/UI. Add the LLM library, configuration and owned persistence behind application ports; update OpenAPI and its generated TypeScript client. Keep full statistics, expanded override/recovery UX and final reliability verification in 1E; no new vendors, LLM proxy, scheduler, strategy, orders, or deployment.

Product basis: `specification/mvp-1/DELIVERY_PLAN.md` (1D), `DECISIONS.md` (1.11–1.17, 1.19–1.24, 1.26, 1.29, 1.38–1.44), `BACKEND.md`, `CONTRACTS.md`, `DATABASE.md` and `ui/UI-16-agent-monitor/SPEC.md`. MVP-1C has been accepted; approve this 1D scope and tasks before coding. Approval does not authorize paid calls or deployment.
