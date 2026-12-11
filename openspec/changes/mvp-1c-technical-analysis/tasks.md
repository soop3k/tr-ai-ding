# Tasks

- [x] 1.1 Inventory existing analysis/job/market-data boundaries and API/UI contracts; reconcile this approved scope with current code and identify exclusive worker paths.
- [x] 1.2 Implement pure typed indicator registry and deterministic SMA/EMA/RSI/MACD/ATR/volume/support-resistance calculations; add reference, warm-up, bounds, tie and insufficient-data tests.
- [x] 1.3 Add immutable analysis input snapshots and technical-result persistence with provenance, algorithm/config versions, content identity, and idempotent result effects; add migration and persistence tests.
- [x] 1.4 Add configuration and manual technical-run API/workflow through existing Job Registry/CrewAI Flow; add request validation, worker integration, result/snapshot reads, and contract/integration tests.
- [x] 1.5 Add UI-16 technical-run configuration, parameter controls, asynchronous status, result/evidence rendering and recoverable/insufficient-data states; add component tests.
- [x] 1.6 Add BDD and Playwright scenarios for a real manual technical run, changed parameters preserving the prior immutable snapshot, and insufficient data.
- [x] 1.7 Run current-revision migrations, unit/component, contract, integration, BDD, Playwright, lint, type, security and Compose checks; obtain independent review and record the actual acceptance evidence.
