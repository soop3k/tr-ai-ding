# Design: capability-based market-data providers

## Scope and compatibility

The existing modular monolith, PostgreSQL model, Job Registry, Outbox/Inbox, native Python-only Flows, Market Data Worker, REST polling and UI-19 remain authoritative. This design adds provider capabilities and routing; it does not add a service, queue, database or workflow engine.

The provider port exposes typed operations: `discover`, `capabilities`, `historical_bars`, `latest_quotes`, `snapshots`, `fundamentals`, `news` (future scope), `calendar`, and `test_connection`. Adapters must reject unsupported capability requests rather than returning an empty or fabricated result.

## Provider roles and current capability boundary

| Provider | Role | Strong fit | Important boundary | Cost posture |
|---|---|---|---|---|
| Alpaca Markets | Primary for US stocks/ETFs | Historical bars, intraday bars, quotes, snapshots, multi-symbol REST requests, pagination, market calendar | Basic/free stock real-time feed is IEX, not consolidated SIP; recent entitlement and feed restrictions must be surfaced | Basic is free; SIP and some real-time coverage require paid entitlement |
| Twelve Data | Optional | International markets, forex/crypto/fundamentals and technical/reference data where configured | Coverage, endpoint weights, plan limits and adjustment semantics vary; Basic is limited and non-commercial | Must work without paid subscription; optional API key and capability discovery |

Source evidence recorded in this design: Alpaca [Market Data API](https://docs.alpaca.markets/us/docs/about-market-data-api), [historical stock data](https://docs.alpaca.markets/us/docs/historical-stock-data-1), [alpaca-py market data](https://alpaca.markets/sdks/python/market_data.html), [snapshots](https://docs.alpaca.markets/us/reference/stocksnapshots-1), [calendar](https://docs.alpaca.markets/us/v1.4.2/reference/getcalendar-1); Twelve Data [API docs](https://twelvedata.com/docs/), [historical limits](https://support.twelvedata.com/en/articles/5656039-getting-historical-prices), and [credits](https://support.twelvedata.com/en/articles/5615854-credits).

## Capability-based routing

A `DataRequest` includes canonical instrument, exchange/MIC, data type, timeframe, requested range, freshness/delay policy, feed policy, adjustment policy, currency and maximum cost/credits. A provider capability record includes provider, provider symbol, market/venue, data type, supported intervals, historical start, freshness class, feed, adjustment modes, pagination/batch support, entitlement, observed quota, and last verification.

The resolver:

1. filters providers that can satisfy every hard requirement;
2. rejects incompatible feed, adjustment, currency, timezone or entitlement combinations;
3. applies configured priorities per market and data type;
4. scores freshness, coverage, remaining quota, request cost, batch efficiency and health;
5. returns a selected route plus an ordered set of compatible fallback candidates;
6. records the decision and capability evidence in the job/import provenance.

Fallback is only allowed before persistence or when the fallback uses the same declared feed and adjustment policy. IEX and SIP data must not be silently merged; adjusted and unadjusted bars must not share a logical series; a fallback that changes methodology creates a separately identified series or a typed `DATA_INCOMPATIBLE` outcome.

Configuration: credentials and enablement remain in `.env`; versioned non-secret route priorities, feed policy, adjustment policy, request limits and acquisition frequencies live in the existing configuration mechanism. Safe defaults: Alpaca `iex` for free US development use, explicit `sip` only when entitlement is configured, and Twelve Data disabled unless configured.

## Alpaca adapter design

Use `alpaca-py` `StockHistoricalDataClient` for stock data and the corresponding request models. Configure `APCA-API-KEY-ID` and `APCA-API-SECRET-KEY` only through secrets. Use REST historical endpoints for MVP-1:

- `StockBarsRequest` for 5m, 15m, 1h and 1D bars;
- `StockQuotesRequest` and latest quote methods for quotes;
- latest snapshots for compact multi-symbol monitoring;
- `TradingClient` calendar access only for market-session metadata, never for orders;
- `NewsClient` remains future-scope and must not expand the current MVP automatically.

Requests must set feed, adjustment, start/end, limit, sort and page token explicitly. Follow `next_page_token` until exhausted, bounded by the job range and provider request budget. Use multi-symbol requests for compatible symbols and split by range when response limits require it. Treat `IEX` as a single-venue feed and label it in every persisted result; do not call it consolidated market data. SIP is optional and entitlement-gated.

Handle 401/403 as authentication or entitlement errors, 429 with provider reset/backoff, 5xx and network failures with bounded exponential backoff plus jitter, and malformed payloads as permanent provider errors. Capture rate-limit headers when available without logging credentials. Use the exchange calendar for open/close, early close, holidays and session-aware incremental windows. Corporate-action adjustment is an explicit request/policy, not an implicit provider default.

## Acquisition and scale

Initial acquisition is REST-only. Each acquisition plan creates deduplicated request intents by provider, feed, symbol set, operation, interval and range. The shared cache/request ledger prevents concurrent equivalent calls. Imports use checkpoints per symbol/interval/range/page token and fetch only missing or open candles.

Scheduling profiles are configuration, not hard-coded agents:

- active positions: highest freshness within quota;
- watchlist: lower cadence and grouped snapshots/bars;
- market-wide screening: batched, delayed or end-of-day windows;
- history: bounded backfill jobs, never repeated on every monitoring cycle;
- fundamentals/news: separate cadence and provider budget.

Keep required 5m, 15m, 1h and 1D timeframes. Higher intervals may be locally aggregated only from compatible, complete lower bars with the same provider/feed/adjustment/timezone and a recorded aggregation version. Never aggregate across a feed or adjustment change.

One request per instrument per cycle is not acceptable as the long-term design. For rough storage planning, daily candles for 10,000 instruments are manageable in PostgreSQL; intraday volume is dominated by interval, retained history and quality/provenance indexes. Final sizing must be measured from actual row widths and target retention before enabling 5,000–10,000 instrument schedules.

## Database and provenance changes

Extend the existing logical model, without a new database technology:

- `market_data_provider_symbol`: provider symbol, venue/MIC, feed eligibility and verification metadata;
- `market_data_provider_capability`: provider, market, data type, interval, coverage, freshness, entitlement, adjustment/feed support and observed limits;
- `market_data_source_status`: status per provider plus feed/market scope, latency, quota snapshot and sanitized error;
- `market_data_candle`: provider, provider symbol, feed, adjustment/price basis, delayed flag, quality flags and fetched timestamp; uniqueness includes feed and adjustment identity;
- `market_data_quote`: provider/feed, quote timestamp, delayed/stale state and quality;
- `market_data_import_run`: requested route, selected provider, feed, adjustment, fallback decisions, request count, quota observations and checkpoints;
- `market_data_request_ledger`: canonical request fingerprint, status, page/checkpoint, expiry and provider response metadata for deduplication;
- immutable snapshots include the selected route, provider version, feed, adjustment, coverage and capability evidence.

Do not duplicate identical candles merely because multiple providers were queried. Store alternate observations only when their provenance or methodology differs and the caller explicitly requested comparison.

## Monitoring and UI

Extend UI-19/source status and monitoring REST with enabled providers, capabilities, feed, market scope, connection state, latency, rate-limit remaining/reset when supplied, batch/request counts, freshness, errors and fallback activity. Never expose API keys, auth headers or raw provider payloads. A successful connection test means only that the tested capability worked for the tested instrument/feed/range.

## Open decisions

1. **Approved:** default US development feed is Alpaca IEX. SIP remains explicitly configured and entitlement-gated.
2. **Approved:** IEX and SIP may be persisted as separate explicitly identified series for the same instrument; routing may not mix them silently.
3. **Approved:** route priorities and non-secret policies use versioned YAML; credentials and provider enablement remain in `.env`; per-run overrides are bounded by the configured allowlist.
4. **Approved:** Twelve Data Basic is acceptable for the intended non-commercial/internal deployment, subject to its documented plan limits and capability checks.
5. **Approved:** MVP-1 planning target is 1,000 instruments; 5,000 and 10,000 instruments remain future capacity studies, not MVP-1 commitments.
