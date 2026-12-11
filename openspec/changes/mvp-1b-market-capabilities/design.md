# Design

## Context

MVP-1A has a Yahoo-specific adapter, persisted provider mappings/status, durable market jobs, and a source-data UI. This increment extends those seams without replacing the Job Registry, outbox/inbox, worker, or observability stack.

## Goals / Non-Goals

**Goals:**

- Define one typed provider port for the two approved sources.
- Keep provider selection, capability checks, fallback, and provenance in market-data services.
- Add bounded REST reads for search, quote, and fundamentals and expose honest source status.
- Preserve existing candle identity, fencing, idempotency, and retention behavior.

**Non-Goals:**

- No provider configuration editor, news, macro data, technical indicators, LLM calls, or AI analysis.
- No guarantee of markets, intervals, or history beyond observed provider capability.
- No new observability platform or alternate job registry.

## Decisions

- Use a protocol-style provider port with Yahoo and Twelve Data adapters; the service selects providers from environment configuration and validates capability before I/O.
- Keep Twelve Data credentials in `TWELVE_DATA_API_KEY`; missing credentials produce `NOT_CONFIGURED`, not a fake healthy source.
- Store only normalized source/provenance and nullable data fields. Fallback attempts are represented in job result/issues rather than mixing incompatible methodologies.
- Add quote/fundamental persistence only where the existing contract requires historical provenance; otherwise return bounded provider snapshots with timestamps and source.
- Use one fallback attempt per request and existing job retry policy for repeated transient failures.

## Risks / Trade-offs

- Provider plans differ by interval, venue, and quota → capability responses and typed unsupported errors are authoritative.
- External API schemas change → adapters validate bounded responses and fail safely without persistence.
- Fallback data may not be methodologically identical → source and fallback reason are always returned and stored; incompatible data is rejected.

## Migration Plan

Apply additive migrations before starting workers. Existing Yahoo candles and jobs remain readable. Rollback disables Twelve Data configuration and leaves existing rows intact; schema rollback is not required for normal application rollback.
