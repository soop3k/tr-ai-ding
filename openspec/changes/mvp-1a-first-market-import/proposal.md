# Proposal

## Why

MVP-1 currently has approved provider and market-data contracts but no accepted
implementation increment that brings a real instrument and historical candles
through the application. MVP-1A establishes the smallest end-to-end slice: a
user selects one supported US stock or ETF, the system imports real Alpaca
market data, persists canonical/provenance-aware records, and exposes the job
and result through existing runtime boundaries.

## What Changes

- Add a typed market-data provider port and capability-based source metadata.
- Implement the Alpaca Market Data API stock historical adapter for US stocks
  and ETFs, with explicit IEX/SIP feed and adjustment policy handling.
- Add canonical instrument, provider mapping, capability/status, candle, and
  import-run persistence using the existing Django/PostgreSQL application.
- Add an idempotent `MARKET_IMPORT` job through the existing Job Registry,
  Outbox/Inbox, FastStream worker, Flow and recovery primitives.
- Add bounded REST operations for source status/test, instrument search/register,
  manual import, import status, and candle reads, preserving MVP-0 error,
  idempotency and authentication contracts.
- Add the minimal UI-19 source/instrument selection and UI-16 import/job result
  path required to demonstrate the slice.
- Verify a real Alpaca smoke path when credentials are available, plus
  deterministic provider tests, failure/retry cases, duplicate prevention,
  provenance, secret redaction, and zero LLM calls.

## Capabilities

### New Capabilities

- `market-data-import`: canonical instrument registration, provider capability
  routing, real historical candle import, provenance, idempotency and bounded
  reads for the first supported market-data slice.

## Impact

- Backend market-data domain, Django migrations/models, provider adapter and
  service ports.
- Existing jobs, messaging, telemetry and REST contract surfaces.
- Frontend UI-16/UI-19 routes and generated/maintained API contracts.
- New Alpaca client dependency and environment-only credentials, with no
  brokerage permissions or order endpoints.
- PostgreSQL schema and Compose worker configuration as required by the
  existing application architecture.
