# Tasks

## 1. Reconcile the 1A implementation boundary

- [x] 1.1 Inventory the current MVP-0 runtime, uncommitted `backend/market_data` and REST edits, existing migrations, contracts and generated artifacts; record owned paths and incompatibilities without overwriting user work, verified by reviewed `git status --short`, path inventory and baseline tests.
- [x] 1.2 Resolve the approved Alpaca client/version and environment configuration using the native package manager, keep credentials environment-only, and verify lock/build, startup validation and `pip check` without requiring live credentials.

## 2. Establish canonical market-data persistence and ports

- [x] 2.1 Implement typed provider request/result/capability/provenance ports in production modules and verify unit tests for supported/unknown capability, feed/adjustment compatibility, bounded ranges and sanitized provider errors.
- [x] 2.2 Add additive Django models and migrations for canonical instruments, provider mappings, source capability/status, candles and import runs, with uniqueness/provenance constraints reconciled to MVP-0; verify migration apply/rollback safety and ORM contract tests.

## 3. Implement and verify the Alpaca 1A adapter

- [x] 3.1 Implement the Alpaca stock historical adapter for US STOCK/ETF bars with explicit IEX/SIP feed, adjustment, pagination, timeout/rate-limit translation and no brokerage APIs; verify deterministic response normalization and malformed/unsupported/error cases without real credentials.
- [x] 3.2 Implement capability-based route selection and idempotent candle upsert/import-run finalization, preserving feed, adjustment, provider symbol, freshness and quality provenance; verify duplicate pages, retry, partial range and incompatible route scenarios.
- [x] 3.3 Run the real Alpaca smoke path for one supported instrument and bounded interval when credentials are available, recording actual feed/entitlement, request behavior and limitations; otherwise record the concrete credential blocker without claiming real integration completion.

## 4. Deliver the durable MARKET_IMPORT flow

- [x] 4.1 Add validated `MARKET_IMPORT` command/job creation through existing REST, Outbox/Inbox, Kafka/FastStream and Python-only Flow boundaries; verify HTTP 202, trace propagation, no inline execution and zero LLM calls.
- [x] 4.2 Add import worker retry/timeout, lease/fencing, idempotency-key and duplicate-effect behavior using existing MVP-0 primitives; verify broker interruption, transient provider failure, stale completion and bounded retry with real PostgreSQL/Kafka integration tests.
- [x] 4.3 Add import status/result and bounded candle read contracts with Problem Details error codes and secret-safe telemetry; verify OpenAPI/contract tests and completed/failed/unsupported polling scenarios.

## 5. Expose the first user slice

- [ ] 5.1 Implement UI-19 source status/test and single-instrument selection/register/import interaction against the real REST API, using read-only Alpaca Assets metadata for authoritative exchange, asset class and status verification; represent undifferentiated active `us_equity` as canonical `US_EQUITY` without guessing STOCK/ETF, including unconfigured/error/stale states and no mock success; verify component tests and a real browser interaction.
- [ ] 5.2 Extend UI-16 job/import progress and result presentation with source/provenance/counts and trace link using existing job polling patterns; verify loading, retry/error and completed states through Playwright against the running stack with dedicated outbound Alpaca egress granted only to the backend and market-data worker components that require it, while retaining internal runtime isolation and unchanged public ports.

## 6. 1A integration acceptance

- [ ] 6.1 Run current-revision migrations, unit/component, contract, integration, BDD, Playwright/E2E, lint, type, security and Compose checks plus strict OpenSpec validation; record exact commands/results and real-smoke limitations in the execution progress.
- [ ] 6.2 Obtain independent code, security and integration review for the exact 1A revision, resolve mandatory findings, demonstrate the end-to-end import, and record product acceptance before any later MVP-1B work or merge.

## Workflow follow-up

- Archive this change only after 1A acceptance and exact-revision review.
- Keep MVP-1B (Twelve Data/fallback/discovery) gated on 1A acceptance.
