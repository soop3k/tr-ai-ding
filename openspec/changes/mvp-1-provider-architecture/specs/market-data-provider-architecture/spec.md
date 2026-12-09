# Market data provider architecture delta

## ADDED Requirements

### Requirement: Route by verified capability

The system SHALL select a provider using instrument/venue, data type, timeframe, historical coverage, freshness, feed, adjustment policy, quota, availability, cost and batch capability, and SHALL record the selected route.

#### Scenario: US stock historical bars

- **WHEN** a caller requests US stock bars for a supported interval
- **THEN** Alpaca is preferred when the configured feed and entitlement satisfy the request; the result records IEX or SIP explicitly

#### Scenario: Incompatible fallback

- **WHEN** the preferred provider is unavailable but a fallback uses a different feed, adjustment policy, currency or timezone
- **THEN** the system rejects silent mixing and returns a typed incompatibility or stores a separately identified series

### Requirement: Use Alpaca Market Data only

The system SHALL use Alpaca stock market-data APIs/official SDK for the primary US stock and ETF path and SHALL NOT create brokerage, account or order functionality as part of this architecture.

#### Scenario: Free development feed

- **WHEN** only the free Alpaca capability is configured
- **THEN** the route uses the explicitly labelled IEX feed or reports unavailable; it never presents IEX as consolidated SIP data

### Requirement: Batch and incremental acquisition

The system SHALL support multi-symbol REST requests, pagination, request deduplication, incremental checkpoints and provider-aware rate limiting before introducing optional streaming.

#### Scenario: Repeated monitoring cycle

- **WHEN** a monitoring cycle covers many instruments
- **THEN** it groups compatible symbols, reuses equivalent in-flight/cache requests, fetches only missing/open ranges, and records quota/request statistics

### Requirement: Preserve provenance and reproducibility

Persisted candles, quotes and analysis snapshots SHALL identify provider, provider symbol, market/feed, adjustment basis, freshness/delay, request range, capability evidence and fetch time.

#### Scenario: Reproducible analysis

- **WHEN** an analysis snapshot is created
- **THEN** it contains the exact provider route and data methodology required to reproduce the input series without silently substituting another feed

### Requirement: Keep complementary providers optional

Twelve Data SHALL remain optional and the application SHALL operate without a paid Twelve Data subscription. Provider-specific unsupported capabilities SHALL be visible rather than fabricated.

#### Scenario: Optional provider disabled

- **WHEN** Twelve Data or Twelve Data is disabled or not configured
- **THEN** no request is sent to that provider, its status is `NOT_CONFIGURED`, and Alpaca routing continues where its verified capability satisfies the request

#### Scenario: Provider capability unavailable

- **WHEN** a provider cannot satisfy the requested market, interval, feed or plan entitlement
- **THEN** the system exposes `UNSUPPORTED_CAPABILITY` or a compatible fallback decision and never returns fabricated data
