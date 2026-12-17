# Design

## Context

MVP-1 already provides Django models and ports for `Instrument`, `ProviderMapping`, `Candle`, immutable technical snapshots/results, AI runs, jobs, usage, and provider-backed registration. The MVP-2 product documents require a modular-monolith extension, no new services or topics, and honest read-side behavior.

## Goals / Non-Goals

**Goals:**

- Build the four approved increments 2A–2D on existing APIs and job flows.
- Keep PostgreSQL as the read source for terminal, watchlist, and dashboard data.
- Preserve immutable snapshots, provenance, idempotency, budgets, and manual-only execution.
- Deliver keyboard-accessible React screens using the existing dark navy shell.

**Non-Goals:**

- Scheduler, automatic import, scanner, signals, strategy/recommendation, portfolio, broker orders, news, alerts, RAG, secrets editing, or backtesting.
- A new charting service, worker, Kafka topic, or provider integration.

## Decisions

1. **Add small read-side models rather than duplicate market data.** Add watchlist entries and validated app settings; derive dashboard and watchlist metrics with ORM subqueries/aggregates over existing candles and results.
2. **Use UUID instrument routes.** Ticker-only routes cannot distinguish venue/currency. New terminal URLs use the canonical instrument UUID while preserving existing MVP-1 routes.
3. **Extend existing read endpoints before adding computation paths.** Candle paging and a side-effect-free indicator preview reuse existing serializers and indicator registry. Saved actions continue through Jobs and existing application services.
4. **Represent paired terminal configuration as JSON with validation.** This avoids duplicating preset/indicator schemas while storing an immutable effective configuration on every run.
5. **Use lightweight client SVG/canvas primitives only if the existing dependency set lacks a licensed chart library.** The server contract and deterministic values remain independent of rendering; no new dependency is required for the first vertical slice.
6. **Keep one default local user.** The current application is unauthenticated for these MVP screens; a single durable settings/watchlist owner preserves the existing contract without inventing account management.

## Risks / Trade-offs

- [Risk] Existing MVP-1 API shapes vary across views. -> Mitigation: add additive fields/endpoints, contract tests, and preserve old response keys.
- [Risk] Indicator values can change if pagination omits warmup history. -> Mitigation: compute from bounded server-side warmup and return warmup/coverage metadata.
- [Risk] Large watchlists can create expensive joins. -> Mitigation: bounded cursor pagination, indexes, select/prefetch, and query-count tests.
- [Risk] The working tree contains unrelated `.codex` runtime state. -> Mitigation: never stage it; keep implementation commits scoped to product files.

## Migration Plan

Create additive Django migrations for watchlist/settings, deploy alongside the existing application, and default missing settings to approved Intraday/full-mode values. Rollback removes only the new tables after the feature is disabled; existing market data, jobs, snapshots, and runs remain intact.
