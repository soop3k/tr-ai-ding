# Design

## Context

MVP-0 already provides Django/DRF REST views, PostgreSQL-backed `Job`, `JobAttempt`, `JobStep`, `Outbox`, and `Inbox` records, Kafka/FastStream consumers, a production Python-only CrewAI diagnostic Flow, OpenTelemetry propagation, and a modular React shell. MVP-1A must add real market behavior without replacing those seams or changing the accepted observability retention policy.

## Goals / Non-Goals

**Goals:**

- Deliver one real provider-backed OHLCV import end to end.
- Reuse the existing job, outbox/inbox, worker, fencing, retry, trace, REST error, and UI conventions.
- Persist canonical instrument identity, candles, provenance, coverage, and bounded quality issues.
- Keep 1A usable without LLM credentials.

**Non-Goals:**

- A second provider, fallback routing, quote/fundamentals, technical indicators, LLM analysis, recommendations, scheduler, or trading execution.
- Replacing the existing job registry or observability stack.
- New telemetry certification or changes to seven-day logs/traces retention.

## Decisions

- **Provider:** use Yahoo Finance Chart API for 1A because the approved delivery plan names it as the first provider and it supports bounded historical OHLCV without an LLM or paid credential. Provider access is isolated behind a port so 1B can add Twelve Data without changing domain behavior.
- **HTTP client:** reuse the locked `httpx` dependency and enforce connect/read timeouts, response-size bounds, status validation, and provider error normalization. Do not add a market-data SDK when the provider contract is small enough for a native adapter.
- **Persistence:** add market-owned Django models for instruments, provider mappings/status, candles, and import runs. Enforce canonical uniqueness at the database layer and use an upsert keyed by instrument, interval, open time, and price basis.
- **Execution:** register `MARKET_IMPORT` and `SOURCE_TEST` in the existing job registry, publish versioned commands through the existing outbox, and execute them through a dedicated Flow/worker dispatch while retaining common attempt and step records.
- **Contracts:** extend the canonical OpenAPI schema and generated TypeScript client; all mutations require UUID `Idempotency-Key`, return 202 plus `Location`, use existing Problem Details, and never expose provider configuration secrets.
- **UI:** add source-data and agent-monitor feature modules to the existing AppShell. All displayed data comes from REST; loading, stale, empty, unavailable, and failure states are explicit.

## Risks / Trade-offs

- **Yahoo availability or throttling** → bounded retries and typed `PROVIDER_UNAVAILABLE`/`RATE_LIMITED` errors; retain successful prior data and never fabricate current prices.
- **Provider timestamps or intervals differ from canonical values** → normalize to UTC, validate OHLCV invariants, record source/quality flags, and reject malformed rows.
- **Schema migration touches durable jobs** → add additive market tables and job policies first; preserve existing MVP-0 tables and migrations.
- **Network access is unavailable in verification** → complete all provider-independent implementation and integration checks; record the real external smoke as BLOCKED rather than claiming it passed.

## Migration Plan

1. Apply additive Django migrations and update the generated REST contract.
2. Deploy/recreate only changed application services in the existing development stack, preserving volumes.
3. Verify source registration, import, persistence, job steps, retry, and UI against isolated data.
4. Roll back by disabling 1A routes/worker policies; do not delete existing MVP-0 data or migrations.
