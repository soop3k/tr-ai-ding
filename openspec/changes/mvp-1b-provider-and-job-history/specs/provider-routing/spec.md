# Provider routing and capability fallback

## ADDED Requirements
### Requirement: support an optional second provider through the existing port
The system MUST expose Twelve Data through the existing typed provider boundary and MUST NOT expose brokerage or order operations.

#### Scenario: unconfigured second provider
- **WHEN** Twelve Data credentials are absent
- **THEN** its source is `NOT_CONFIGURED`, no provider call is attempted, and the UI does not claim successful coverage

#### Scenario: verified provider route
- **WHEN** a request matches a verified Twelve Data capability
- **THEN** the resolver may select it, records provider/symbol/capability/feed provenance, and normalizes the response through the common port

### Requirement: route and fallback by capability
The resolver MUST select only compatible capabilities and MUST fall back to another compatible configured provider after a transient/unavailable provider result without hiding the original route/error.

#### Scenario: unsupported capability
- **WHEN** neither configured provider supports the requested instrument, interval, range or entitlement
- **THEN** the job becomes a typed unsupported/unavailable result and no fabricated candles are persisted

### Requirement: preserve session and quality provenance
The import path MUST account for verified trading-session coverage, preserve missing/open-candle and delayed/stale quality flags, and keep duplicate imports idempotent.

#### Scenario: repeated or partial range
- **WHEN** an import overlaps existing provider data or has a missing session range
- **THEN** only missing/open data is fetched and upserted, duplicate effects are avoided, and quality/provenance remain queryable
