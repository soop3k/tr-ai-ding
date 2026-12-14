# Tasks

- [x] 1.1 Inventory existing analysis/job/market-data boundaries and API/UI contracts; reconcile this approved scope with current code and identify exclusive worker paths.
- [x] 1.2 Implement pure typed indicator registry and deterministic SMA/EMA/RSI/MACD/ATR/volume/support-resistance calculations; add reference, warm-up, bounds, tie and insufficient-data tests.
- [x] 1.3 Add immutable analysis input snapshots and technical-result persistence with provenance, algorithm/config versions, content identity, and idempotent result effects; add migration and persistence tests.
- [x] 1.4 Add configuration and manual technical-run API/workflow through existing Job Registry/CrewAI Flow; add request validation, worker integration, result/snapshot reads, and contract/integration tests.
- [x] 1.5 Add UI-16 technical-run configuration, parameter controls, asynchronous status, result/evidence rendering and recoverable/insufficient-data states; add component tests.
- [x] 1.6 Add BDD and Playwright scenarios for a real manual technical run, changed parameters preserving the prior immutable snapshot, and insufficient data.
- [x] 1.7 Run current-revision migrations, unit/component, contract, integration, BDD, Playwright, lint, type, security and Compose checks; obtain independent review and record the actual acceptance evidence.
- [x] 2.1 Acquire missing compatible closed candles before a technical snapshot using the shared market-data path. Record acquisition and calculation in the same job and expose actionable failures.
- [x] 2.2 Verify cached input, missing input, provider failure, and immutable snapshots through the affected worker and UI paths.

Verification: 13 isolated technical and full-analysis worker integration tests and 19 frontend tests passed. TypeScript and Ruff checks passed. In a live 55-day NVDA daily run, the technical job reused 19 closed candles, saved 18 through Alpaca IEX, froze 37 candles, and produced 18 SMA20 values. Both recorded job steps completed.

Queue follow-up: completed technical jobs reopen the stored result and evidence from job details. TypeScript, 18 affected component tests and all three technical-analysis Playwright scenarios passed, including reopening the same persisted SMA result from the queue.
