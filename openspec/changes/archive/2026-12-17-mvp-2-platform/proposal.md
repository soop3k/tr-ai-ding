# Proposal

## Why

MVP-1 can import data and run analyses, but it does not yet provide the persistent analyst workspace promised by the product: a local instrument catalog, manual watchlist, two-series terminal, durable preferences, and a database-backed dashboard. MVP-2 turns those isolated capabilities into a usable product while preserving manual execution and the existing provenance, budget, and snapshot guarantees.

## What Changes

- Add a bounded local instrument catalog with explicit provider search and registration.
- Add a persistent, duplicate-safe manual watchlist with Full/Technical/Off monitoring preference; adding or reading it never starts a job or calls a provider.
- Add a database-backed dashboard with watchlist, analysis, freshness, cost, active-job, and error aggregates.
- Add a two-series analysis terminal with paginated PostgreSQL candles, provenance, synchronized time navigation, indicator layers, read-only technical previews, and immutable snapshot review.
- Add analysis presets (Intraday and Swing), independent main/confirmation intervals and ranges, indicator configuration, and persistent non-secret UI preferences.
- Extend analysis history and manual action flows so refresh, technical analysis, and AI analysis remain separate and AI is never automatic.
- Preserve existing MVP-1 REST contracts, job infrastructure, provider routing, budgets, immutable evidence, and UI-16 monitoring.

## Capabilities

### New Capabilities

- `instrument-watchlist`: Local instrument catalog and persistent manual watchlist behavior.
- `analysis-terminal`: Two-series terminal reads, indicator layers, previews, snapshots, and history navigation.
- `analysis-configuration`: Presets, per-series settings, and durable non-secret preferences.
- `dashboard-read-model`: Database-backed dashboard aggregates and safe refresh behavior.

### Modified Capabilities

- None. Existing MVP-1 capabilities remain compatible; the new capabilities compose with them.

## Impact

- Django models and migrations for watchlist entries, analysis configuration, and app settings.
- New bounded REST views and OpenAPI/client updates under `/api/v1`.
- Existing market-data read, technical-analysis, AI-analysis, and job-history services extended through their current ports.
- React navigation and five product screens: dashboard, watchlist, terminal, analysis configuration, and settings.
- Contract, domain, integration, and Playwright coverage; no new services, workers, Kafka topics, secrets, or LLM calls for reads or Python previews.
