# Spec Delta

## Purpose

Provides the first real market-data capability: users can identify one supported
US instrument, import historical candles through an explicitly selected source,
and read durable, provenance-aware results without brokerage or LLM behavior.

## ADDED Requirements

### Requirement: Report provider capability and configuration safely

The system SHALL report configured market-data providers, supported capability
boundaries, feed and adjustment policy, and safe availability status without
returning credentials.

#### Scenario: Source status is available

- **WHEN** a client requests market-data source status
- **THEN** the response identifies the primary Alpaca market-data route, its
  explicit IEX or SIP feed state, supported US stock/ETF scope, and any
  configured optional source without exposing secrets

#### Scenario: Source is not configured

- **WHEN** required provider credentials are absent
- **THEN** the source is reported as `NOT_CONFIGURED`, no network call is made,
  and the response remains a valid safe contract

### Requirement: Register a canonical instrument and provider mapping

The system SHALL register an instrument only with a verified canonical ticker,
venue, provider asset class/status, currency, and provider-symbol mapping,
idempotently. When Alpaca Assets cannot distinguish STOCK from ETF, the
canonical type SHALL remain `US_EQUITY` rather than inferring a narrower type.
For Alpaca-backed discovery, verification SHALL use the read-only Alpaca Assets
API; no order-execution or other brokerage operation is in scope.

#### Scenario: Register supported instrument

- **WHEN** a client submits a valid active US equity provider symbol with
  authoritative exchange and asset-class metadata
- **THEN** the system returns the canonical instrument and mapping without
  creating a duplicate identity

#### Scenario: Discover authoritative Alpaca metadata

- **WHEN** a client searches Alpaca instruments or registers an unmapped symbol
- **THEN** the system reads the Alpaca Assets API and uses its exchange, asset
  class and active/status metadata to verify the canonical identity before
  creating an idempotent mapping; if the asset class is `us_equity` without a
  narrower subtype, it registers as `US_EQUITY` and does not guess STOCK/ETF

#### Scenario: Reject ambiguous identity

- **WHEN** the provider response cannot verify the requested venue or type
- **THEN** the system returns a typed validation or capability error and stores
  no incomplete instrument mapping

### Requirement: Import historical candles through the selected capability

The system SHALL accept a bounded manual import for one registered instrument,
select a compatible provider/feed/adjustment route, validate normalized candles,
and persist provenance for every imported series.

#### Scenario: Successful real import

- **WHEN** a client requests a supported interval and bounded date/history range
  for a registered US stock or ETF
- **THEN** the system creates an asynchronous `MARKET_IMPORT` job, fetches real
  provider data through REST, persists idempotent candles, and exposes counts,
  selected route, freshness/delay, feed, adjustment and quality metadata

#### Scenario: Unsupported capability

- **WHEN** the requested instrument, interval, feed or adjustment is not
  supported by the selected route
- **THEN** the system returns a typed `UNSUPPORTED_CAPABILITY` or
  `DATA_INCOMPATIBLE` outcome and does not write misleading candles

#### Scenario: Malformed provider data

- **WHEN** a provider response contains invalid OHLCV, timestamps, currency or
  adjustment semantics
- **THEN** the import fails safely with a sanitized error, preserves valid prior
  data, and records the failed job attempt

### Requirement: Make imports durable and idempotent

The system SHALL execute imports through the existing durable job, outbox,
inbox and worker boundaries with bounded retry, timeout, lease fencing and
duplicate-effect protection.

#### Scenario: Duplicate import request

- **WHEN** an identical active import is submitted again with the same or a new
  idempotency key
- **THEN** the existing job is returned and no duplicate active effect is
  created

#### Scenario: Retry after transient provider failure

- **WHEN** a provider call times out or is rate-limited before completion
- **THEN** the attempt is recorded with a sanitized error and a bounded retry
  may continue without duplicating already persisted candles

#### Scenario: Stale attempt completes late

- **WHEN** an expired or superseded worker attempt returns after a retry owns the
  job
- **THEN** its result is fenced out and cannot alter the accepted import run or
  candle records

### Requirement: Expose bounded import results

The system SHALL expose import status and candle reads with stable identifiers,
UTC timestamps, bounded pagination/ranges, source provenance and explicit
quality flags.

#### Scenario: Poll completed import

- **WHEN** a client polls a completed import job and requests its candles
- **THEN** the API returns the terminal summary and bounded OHLCV records with
  provider, symbol, feed, adjustment, delayed/stale and quality fields

#### Scenario: Read outside the supported range

- **WHEN** a candle query exceeds the configured range or requests an unknown
  instrument
- **THEN** the API returns a bounded validation or not-found Problem Details
  response without performing an unbounded provider call

### Requirement: Keep the first slice Python-only and secret-safe

The first import flow SHALL use no LLM or brokerage operation, and credentials
MUST remain environment-only and absent from API responses, logs, traces and
durable market-data records. Only the backend and market-data worker
components that require external Alpaca market-data or read-only Assets API
calls MAY use a dedicated outbound Docker network; they retain the existing
internal runtime network, while unrelated services remain internal and public
ports SHALL remain unchanged.

#### Scenario: Import without LLM credentials

- **WHEN** an instrument import runs with no LLM configuration
- **THEN** the Python-only import can complete or report only provider-specific
  configuration status, without attempting an LLM call

#### Scenario: Provider failure is logged safely

- **WHEN** an external provider returns an error containing sensitive details
- **THEN** the job, trace and log contain only a bounded error code/summary and
  no credential, authorization header or raw response secret
