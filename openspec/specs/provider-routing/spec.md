# provider-routing Specification

## Purpose

Select market-data providers by verified instrument identity and capability, and retain source provenance for data, status checks, and imports.

## Requirements

### Requirement: use approved market-data sources and identity
The system MUST use Alpaca Market Data API as primary for US stocks and ETFs and MAY use configured Twelve Data only where verified capabilities satisfy the request. It MUST NOT implement or select Yahoo, brokerage, account-management or order APIs. Instrument search MUST be bounded and registration MUST require explicit identity, including venue/exchange (MIC where available), instrument type and currency where applicable.

#### Scenario: select and register a searched instrument
- **WHEN** a user searches and selects a result
- **THEN** the selected symbol and venue/type/currency identity are explicit and the system does not silently register an ambiguous ticker

#### Scenario: Alpaca feed entitlement
- **WHEN** the default Alpaca development route returns IEX data
- **THEN** the result explicitly identifies IEX and does not imply SIP; SIP is selectable only when entitlement is verified

### Requirement: expose quotes, fundamentals and source status honestly
The system MUST expose quote and basic fundamental data, including market capitalization, sector and industry where available, with source, as-of/freshness and provenance. Unsupported or unavailable fields MUST remain explicitly unavailable/null; responses MUST NOT fabricate values. Source status MUST distinguish configured/available, not configured and capability-limited states without leaking secrets.

#### Scenario: supported and missing fields
- **WHEN** a quote/fundamentals response has only partial provider coverage
- **THEN** available fields carry source/time provenance and unsupported or missing fields are explicitly represented without inferred values

#### Scenario: source is not configured
- **WHEN** a provider is disabled or lacks credentials
- **THEN** its status is `NOT_CONFIGURED`, no provider call is attempted, and the UI does not claim coverage

### Requirement: support an optional second provider through the existing port
The system MUST expose optional Twelve Data through the existing typed provider boundary. Default paid market-data subscriptions MUST be zero; Twelve Data Basic is allowed for non-commercial/internal use subject to its documented limits.

#### Scenario: unconfigured second provider
- **WHEN** Twelve Data credentials are absent
- **THEN** its source is `NOT_CONFIGURED`, no provider call is attempted, and the UI does not claim successful coverage

#### Scenario: verified provider route
- **WHEN** a request matches a verified Twelve Data capability
- **THEN** the resolver may select it, records provider/symbol/capability/feed provenance, and normalizes the response through the common port

### Requirement: route and fallback by capability
The resolver MUST select only compatible capabilities for the complete request and fall back only to a compatible configured provider after an eligible failure, retaining the original route and error. It MUST NOT silently mix incompatible data series.

#### Scenario: unsupported capability
- **WHEN** neither configured provider supports the requested instrument, interval, range or entitlement
- **THEN** the job becomes a typed unsupported/unavailable result and no fabricated candles are persisted

#### Scenario: route all request dimensions
- **WHEN** providers differ in instrument/venue, data type, timeframe, coverage, freshness, feed, adjustment, quota, availability, cost or batch capability
- **THEN** the resolver selects only a provider whose verified capability satisfies the complete request

#### Scenario: incompatible fallback
- **WHEN** a second provider can answer only using a different feed, adjustment, currency, timezone or methodology
- **THEN** the resolver does not silently substitute it and returns a typed incompatibility or distinct series identity, preserving the original route/error

### Requirement: preserve session and quality provenance
The import path MUST account for verified trading-session coverage, preserve missing/open-candle, partial, delayed/stale quality and source/feed/adjustment provenance, and keep duplicate imports idempotent. Requested markets, timeframes and history are not guaranteed beyond actual provider capability; unsupported coverage is reported, not synthesized.

#### Scenario: repeated or partial range
- **WHEN** an import overlaps existing provider data or has a missing session range
- **THEN** only missing/open data is fetched and upserted, duplicate effects are avoided, and quality/provenance remain queryable

### Requirement: configure an import from discovered listings
The import form MUST allow the user to choose a configured provider, a specific listing, a supported interval and an explicit date range. Listing discovery MUST use verified mappings, bounded provider metadata or operator-configured listing metadata. It MUST NOT depend on a shipped list of ticker symbols.

#### Scenario: import a listing outside the previous diagnostic window
- **WHEN** the user submits a registered listing with an explicit range supported by the selected provider
- **THEN** the worker verifies the selected series against the provider response and persists matching data with provenance

#### Scenario: the provider cannot supply the selected series
- **WHEN** the feed, listing, interval or requested data is unavailable
- **THEN** the UI shows the available validation or job failure, without silently substituting a different instrument or feed
