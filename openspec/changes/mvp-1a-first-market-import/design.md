# Design

## Context

MVP-0 provides the Django/PostgreSQL Job Registry, transactional Outbox/Inbox,
FastStream worker, lease/fencing, telemetry and diagnostic Flow boundaries.
MVP-1A adds market data through those seams; it must not create a second job
registry, workflow engine, database, or messaging contract. The approved MVP-1
provider architecture requires Alpaca as the primary US stock/ETF market-data
source, explicit IEX/SIP semantics, capability-based routing, provenance and
REST batch acquisition.

## Goals / Non-Goals

**Goals:**

- Deliver one executable manual import slice from REST/UI through Kafka and a
  Python-only Flow to PostgreSQL and bounded reads.
- Keep provider SDK details behind a typed port and normalize responses into
  canonical domain records.
- Make identity, route selection, provenance, idempotency, retries and stale
  attempt fencing observable and testable.
- Demonstrate a real Alpaca smoke path when environment credentials are
  available, while keeping deterministic tests independent of external quota.
- Discover and verify canonical instrument metadata through Alpaca's read-only
  Assets API, without adding orders, trading, or other brokerage behavior.

**Non-Goals:**

- Twelve Data, provider fallback across incompatible semantics, scheduler,
  WebSocket streaming, technical indicators, CrewAI/LLM analysis, brokerage or
  order execution.
- Full instrument catalog, multi-symbol batching beyond the minimal bounded
  seam, or production VPS deployment.

## Decisions

### Reuse MVP-0 job and messaging boundaries

`MARKET_IMPORT` is a typed business job entering the existing REST → outbox →
Kafka/FastStream → worker → Flow path. This preserves proven ack, dedup and
fencing semantics. A second queue or market-specific registry would duplicate
durability and make recovery ambiguous.

### Use a provider port with private adapters

The domain owns normalized request/result and capability types. The Alpaca
adapter owns SDK request models, pagination, response parsing, rate-limit
details and provider error translation. This keeps future Twelve Data work from
leaking provider-specific semantics into models or REST contracts.

### Persist canonical identity and provenance together

Instrument identity is keyed by venue/ticker/type, while provider mappings are
separate. Candle uniqueness includes instrument, interval, open time, feed and
adjustment basis. Import runs retain selected route, requested/actual range,
provider symbol, freshness, request/checkpoint and quality observations.

### Use Alpaca Assets only for authoritative identity discovery

The instrument discovery/register path uses the Alpaca Assets API in read-only
mode to obtain exchange, asset class and status. It accepts only active
`us_equity` identities compatible with the market-data adapter and represents
an Assets result that lacks a STOCK/ETF distinction as canonical `US_EQUITY`;
it never guesses a narrower subtype. Provider failures become sanitized typed
errors, and no order or brokerage functionality is imported.

### Treat feed and adjustment as compatibility constraints

The resolver filters unsupported capability combinations before fetching. It
never silently mixes IEX with SIP, adjusted with raw, currencies, timezones or
calendars. Unknown capability is unsupported for 1A.

### Keep credentials and network effects at the adapter boundary

Provider credentials are read from environment-backed settings only. The
adapter returns sanitized typed errors and bounded metadata; raw responses,
headers and secrets never enter jobs, logs, traces or database records.
The backend and market-data worker receive a dedicated outbound Docker network
for the Alpaca calls they require, while retaining the existing internal
runtime network. Other runtime services remain internal and no additional
public ports are exposed. Credentials are passed only from environment-backed
runtime configuration to those components.

## Risks / Trade-offs

- **Provider entitlement or quota differs from configuration** → record the
  capability/status result, return typed unavailable/rate-limit errors, and
  require the real smoke test to name its feed and entitlement.
- **Provider data timestamps or adjustment policy are incompatible** → reject
  the batch before upsert and preserve prior series.
- **Crash after external fetch before checkpoint** → use request fingerprints,
  idempotent candle keys and import-run checkpoints; document possible provider
  duplicate calls without duplicate database effects.
- **Existing uncommitted market-data edits overlap this scope** → inventory and
  preserve them, reuse only after tests and review establish compatibility, and
  do not overwrite unrelated user work.
- **Alpaca credentials are unavailable** → continue deterministic/unit/contract
  and provider-sandbox tests, but leave the real smoke criterion explicitly
  blocked rather than claiming completion.

## Migration Plan

1. Reconcile existing MVP-0 models, migrations, REST contracts and uncommitted
   market-data edits before changing overlapping paths.
2. Add market-data migrations and bounded runtime services behind feature-safe
   configuration; apply migrations in the isolated Compose stack.
3. Run deterministic and real-service checks, then demonstrate the manual
   import with a configured Alpaca environment.
4. Roll back by disabling the MARKET_IMPORT route and retaining additive tables;
   do not delete imported candles or job history during rollback.

## Open Questions

- Exact Alpaca SDK version and the final supported interval set must be fixed
  from the available package index and provider capability response during task
  execution; they do not change the external 1A contract.
