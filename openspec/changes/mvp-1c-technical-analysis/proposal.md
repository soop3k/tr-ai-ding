# MVP-1C deterministic technical analysis

## Why
MVP-1A/1B provide persisted market data and job workflows, but users cannot run, inspect, or reproduce a deterministic technical calculation. MVP-1C delivers the approved technical-only path; it does not call an LLM.

## Scope
- Add reusable, deterministic SMA, EMA, RSI, MACD, ATR, volume mean/relative volume, and support/resistance calculations through a small typed registry.
- Freeze the exact closed-candle inputs, instrument/interval, selected indicators and parameters, route/provenance, and algorithm versions into an immutable snapshot before calculation.
- Add a manual asynchronous TECHNICAL_ANALYSIS job using the existing Job Registry, CrewAI Flow, API, and result references; validate request/parameters and report insufficient inputs explicitly.
- Expose allowed indicators/defaults/parameter bounds via configuration API, and add the UI-16 run form, result values/units/timestamps, and evidence/snapshot navigation.
- Keep results and prior snapshots immutable across later runs or market-data updates.

## Out of scope
AI/LLM agents and full analysis (MVP-1D); expanded monitoring/DLQ/retention work (MVP-1E); market scheduling (MVP-3); strategies, trade recommendations/signals, execution, and backtesting; new public infrastructure or an indicator plugin framework.

## Product basis
`specification/mvp-1/DELIVERY_PLAN.md` (1C); `BACKEND.md` (Technika 1.18 and TechnicalAnalysis Flow); `DECISIONS.md` (1.17, 1.18); `CONTRACTS.md` (analysis configuration, technical-run, run and snapshot contracts); `DATABASE.md` (technical result and immutable snapshot); `ui/UI-16-agent-monitor/SPEC.md`.

## Approval
The user explicitly approved implementation of the remaining MVP-1 parts after accepting MVP-1B on 2026-12-10. This change scopes the next sequential increment, 1C; 1D and 1E remain gated by 1C and 1D acceptance respectively.
