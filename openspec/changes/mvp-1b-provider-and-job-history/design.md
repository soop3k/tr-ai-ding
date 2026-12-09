# Design

## Provider boundary
Reuse the existing `MarketDataProvider` port and capability records. Alpaca remains the primary provider for verified US equity bars. Twelve Data is optional and is selected only when its configured capability satisfies the request. The resolver records the selected route, provider symbol, feed/adjustment, entitlement and provenance. Provider errors are translated to the existing sanitized error model.

Twelve Data uses its market-data API only. No brokerage/order client is introduced. Secrets remain environment-only (`TWELVE_DATA_API_KEY` or the repository-approved equivalent); missing configuration is explicit `NOT_CONFIGURED` and never a mock success.

## Data quality
Provider responses are normalized through the port. Session-aware ranges and missing/open candles are calculated from the verified market session/calendar metadata available in the provider capability. Upserts remain idempotent and preserve source, route, freshness, delayed/stale and quality provenance.

## Job history
Add a bounded, read-only `GET /api/v1/system/jobs` endpoint over existing jobs. Filters include status, job type, instrument and time range; sort is `created_at DESC`; pagination is bounded. The response exposes sanitized job summary fields and links to the existing job detail/status endpoint. UI-16 renders loading, empty, error and paginated history states and links each row to `/agents?job=<id>`. No unbounded query or secret/error payload is exposed.

## Verification
Use deterministic adapter/contract tests, PostgreSQL/Kafka integration where affected, real provider smoke for each configured provider, Playwright for source fallback and job-history navigation, and independent code/security review. Scheduler work remains excluded.
