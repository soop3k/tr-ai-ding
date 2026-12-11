# Proposal

## Why

MVP-0 proves the application execution path with a deterministic diagnostic job, but it has no real market data or user-visible integration workflow. MVP-1A delivers the first useful product slice: a real provider-backed import for one instrument, persisted candles, and a shared execution view that makes the work observable without requiring an LLM.

## What Changes

- Add one real market-data provider adapter, initially Yahoo Finance Chart API, with explicit source status and capability reporting.
- Add instrument registration, source test, manual import, candle persistence, coverage, provenance, and quality information.
- Execute imports through the existing Job Registry, transactional outbox, Kafka/FastStream worker, and a Python-only CrewAI Flow.
- Add idempotent import commands, bounded retry/timeout/cancellation/recovery behavior, and durable Python step execution records.
- Add REST endpoints and real UI-16/19 views for sources, instruments, import submission, job progress, steps, result coverage, errors, and retry.
- Preserve existing MVP-0 observability configuration and seven-day log/trace retention.

## Capabilities

### New Capabilities

- `market-data-import`: provider-backed instrument registration, source testing, manual OHLCV import, persistence, coverage, and provenance.
- `execution-monitoring`: shared Python/AI-compatible job and step monitoring for market imports, including history, retry, and safe error states.

### Modified Capabilities

- None. Existing diagnostic-job behavior remains compatible and is reused as the execution foundation.

## Impact

- Backend: new market-data domain modules, PostgreSQL migrations, provider HTTP adapter, job types, Kafka command envelopes, REST routes, and generated OpenAPI/TypeScript contracts.
- Frontend: real `/agents` and `/settings/sources` module views integrated with the existing AppShell and REST client.
- Runtime: one versioned Python dependency or existing HTTP client, provider configuration via environment, and no LLM credentials required for 1A.
- Verification: real provider smoke where network access is available, persisted-data REST integration, Kafka path, and applicable UI/browser checks.
