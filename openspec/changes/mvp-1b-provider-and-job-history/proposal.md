# MVP-1B Provider Routing and Import History

## Why
MVP-1A delivers a real Alpaca import but the application cannot yet use a second market-data source or reopen previously submitted imports after leaving the source page. MVP-1B adds the approved two-provider path and makes UI-16 useful as a durable job history/detail entry point.

## Scope
- Add the optional Twelve Data adapter through the existing typed provider port, with explicit capability discovery, source testing, routing/fallback, provenance and sanitized errors.
- Extend the market-data model/service path for quotes/fundamentals and session-aware gap/quality/upsert behavior only where provider capabilities are verified.
- Add a durable `GET /api/v1/system/jobs` list contract with bounded filters/pagination and a UI-16 history list linking to existing job detail monitoring.
- Verify both providers only in their actually configured/entitled ranges; no fabricated success when credentials or capability are unavailable.

## Out of scope
Business scheduling/automatic import cycles (MVP-3), indicators (MVP-1C), AI analysis (MVP-1D), full monitoring metrics/DAG/DLQ/retention (MVP-1E), orders or brokerage APIs, and new public ports.
