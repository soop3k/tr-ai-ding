# Proposal: MVP-1 provider architecture — Alpaca primary

## Why

MVP-1 currently treats providers as a global primary/fallback pair. That does not express materially different feeds, entitlements, adjustment policies, market coverage, or quota behavior. Alpaca Markets is a better primary for US stocks and ETFs when the application explicitly records whether it is using free IEX data or paid SIP data.

## What changes

- Introduce Alpaca Markets as the primary market-data provider for US stocks and ETFs, using the Alpaca Market Data API only; no brokerage, account, order, or trading integration.
- Replace global primary/fallback selection with capability-based routing by instrument, exchange, data type, timeframe, coverage, freshness, feed, adjustment policy, quota, availability, cost, and batch support.
- Keep Twelve Data optional/configurable for uncovered markets or data types. The application remains usable without a paid Twelve Data subscription.
- Add provenance, feed, adjustment, freshness, quota and fallback metadata to provider capabilities, imports, candles, quotes, snapshots and monitoring contracts.
- Design REST batch acquisition, incremental checkpoints, request deduplication, provider-aware limits and market-aware scheduling for future scale; WebSocket streaming remains optional and is not an MVP-1 dependency.

## Explicit non-goals

- No Alpaca brokerage integration or automated order execution.
- No mandatory SIP subscription, paid provider subscription, or live WebSocket dependency.
- No implementation code in this change. The change updates specifications, design, contracts and future implementation tasks only.

## Impact

This supersedes only provider-selection decisions that conflict with the new architecture: MVP-1 decision 1.02 and the provider portion of 1.50. Existing OHLCV, supported timeframe, provenance, immutable snapshot, idempotency, retry, retention, observability, security and acceptance requirements remain in force.

## Approval

Product approval recorded 2026-12-09. Approved decisions: Alpaca IEX as the zero-cost US development feed; separate IEX/SIP series; versioned YAML routing policy with `.env` secrets; Yahoo Finance removed; Twelve Data Basic accepted for internal/non-commercial use; MVP-1 capacity target of 1,000 instruments. Application implementation remains a separate execution step.
