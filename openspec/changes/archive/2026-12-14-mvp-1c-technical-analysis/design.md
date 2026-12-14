# Design — MVP-1C

## Boundaries
- Keep indicator calculations in the approved `technical_analysis` domain/application boundary. No ORM, provider SDK, HTTP, LLM or framework dependencies in the calculation functions.
- Use one versioned registry of the supported indicators and validated parameter schemas; do not build a dynamic plugin framework.
- Reuse canonical instrument data, existing market-data read port, Job Registry/outbox/inbox, worker and trace infrastructure. No second job registry.
- Snapshot creation and result persistence use the existing analysis/snapshot boundaries and idempotent step effects. Do not hold a DB transaction while loading external data or calculating.
- Before freezing a new snapshot, reuse market-data acquisition for missing closed candles in the requested interval and range. Use verified session coverage when available. With unknown coverage, fetch the uncovered edges without inferring internal missing sessions. Carry the acquisition outcome in the snapshot and retain the same provider, symbol, feed, currency and adjustment as any cached series.

## Numerical contract
- Input candles are ordered by `open_time`, limited to the requested interval/range, and closed candles only by default. Never use future candles or fill gaps with synthetic values.
- Defaults: SMA(20, 50); EMA(20, 50); Wilder RSI(14); MACD(12, 26, 9); Wilder ATR(14); volume mean(20) and relative volume (latest volume divided by the mean); support/resistance over the latest 50 closed candles using local pivots with two candles on each side.
- SMA is the arithmetic mean of the full trailing window. EMA seeds with the first full-window SMA then uses alpha `2/(period+1)`. RSI/ATR seed from the first period's arithmetic mean and then use Wilder smoothing. MACD uses the same SMA-seeded EMA for fast, slow, and signal series; signal begins after the MACD line has enough observations.
- A local pivot is a high/low at least as extreme as its two neighbors on both sides; a tied plateau resolves to its earliest candle. Return the nearest distinct support and resistance levels in the lookback, with pivot candle timestamps. These are descriptive levels, not trading signals.
- Validate bounded positive parameters and adequate observations. Missing/zero-denominator inputs yield explicit insufficient/unavailable result status, never zero, NaN, or Infinity. Use decimal-safe serialization; calculation precision and rounding are explicit and versioned.

## Persistence and API
- Store exact input snapshot identity/hash, normalized candles and provenance, selected indicator keys/parameters, algorithm versions, and run configuration before calculation. The snapshot is append-only/immutable.
- Persist per-indicator structured values, units, timestamps, quality/status and evidence references, then link the completed Job to its technical result. A repeated command is idempotent; a changed parameter set creates a new run/snapshot and never rewrites an earlier result.
- Reuse `/api/v1/analysis/configuration`, `POST /api/v1/analysis/technical-runs`, `GET /api/v1/analysis/runs/{id}`, and bounded snapshot/evidence access. Return accepted job identity and typed validation/insufficient-data outcomes through existing contracts.

## UI
- UI-16 form allows only configured indicators and bounded per-run parameters. Show selected interval/range and data limitations before submission.
- Show data acquisition and calculation as distinct steps of the same job. Reuse an existing immutable snapshot on retry.
- Show asynchronous status, each computed value/series, units, effective parameters/version, timestamp, quality, and snapshot/evidence link. Distinguish loading, empty, insufficient data, stale data and recoverable errors. No recommendation, buy/sell signal or pretend value.

## Verification
Reference-vector/unit tests cover every supported calculation, warm-up, tie and insufficient-data boundary. Integration tests exercise immutable snapshots, job lifecycle, idempotency and result retrieval. BDD and Playwright cover manual run, parameter changes preserving prior snapshots, and insufficient inputs. Required Compose checks, current migrations, independent review and security checks apply per approved MVP quality criteria.
