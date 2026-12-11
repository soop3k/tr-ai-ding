# Proposal

> **SUPERSEDED — DO NOT IMPLEMENT.** This Yahoo-based proposal is retained only as historical planning/execution evidence. The approved consolidated MVP-1B scope is `mvp-1b-provider-and-job-history`; use that change as the sole implementation plan. Historical checked tasks/evidence below are intentionally preserved and do not authorize Yahoo in the approved provider architecture.

## Why

MVP-1A can import persisted OHLCV from Yahoo, but it has no interchangeable second source, discovery/search, quote, or fundamentals path. MVP-1B adds those capabilities while preserving the working job, persistence, provenance, and fallback boundaries.

## What Changes

- Add Twelve Data as an environment-configured second market-data provider.
- Introduce a shared provider contract for capabilities, search, candles, quote, fundamentals, and connection testing.
- Add bounded instrument search and explicit venue/currency/type selection before registration.
- Add quote and fundamentals reads with timestamps, provenance, nullable unsupported fields, and safe unavailable/configuration states.
- Add primary/fallback selection for compatible candle requests and persist the source actually used.
- Extend capability/status responses and UI source/instrument flows without adding provider configuration editing.
- Keep Yahoo behavior, existing MVP-0 observability, and the seven-day infrastructure retention policy unchanged.

## Capabilities

### New Capabilities

- `market-data-capabilities`: provider capabilities, search, quote, fundamentals, fallback, and provenance-aware market-data reads.

### Modified Capabilities

- `market-data-import`: extend the existing import behavior to use the shared provider port and compatible fallback source.

## Impact

Affected code includes `backend/market_data`, job payload/provider selection, REST/OpenAPI contracts, source-data UI, Compose environment configuration, and additive database fields for quote/fundamental snapshots if required. Twelve Data remains `NOT_CONFIGURED` unless `TWELVE_DATA_API_KEY` is present; no credentials are stored in the database, API responses, or logs.
