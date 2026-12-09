# MVP-1A progress

## 2026-12-09 — preparation and dependency boundary

- Branch: `mvp-1a-first-market-import`, based on current OMX experiment
  revision `0f21b8f`; existing dirty MVP-1 edits were preserved.
- OpenSpec plan: `mvp-1a-first-market-import`, strict validation PASS.
- Task 1.1 PASS: read-only inventory found only partial market-data source
  presentation, no production models/ports/adapters/migrations, and an
  unapproved Tiingo/synchronous source-test drift. Host Python tooling is not
  installed; Docker-backed checks are the supported runner.
- Task 1.2 PASS: Alpaca client `alpaca-py==0.45.0` added through the native
  dependency files; `sseclient-py` reconciled to `1.9.0`; credentials remain
  environment-only; provider configuration is Alpaca primary with optional
  Twelve Data and explicit IEX/SIP feed.
- Verification: `docker compose build backend` PASS; `pip check` PASS; `python
  manage.py check` PASS; `task docker:config` PASS; `git diff --check` PASS.
- Task 2.1 PASS: typed provider-neutral request/result/capability/provenance
  contracts added in `backend/market_data/provider_port.py`; focused provider
  tests pass (6 tests), including capability, compatibility, bounds and error
  sanitization behavior.
- Task 2.2 PASS: additive `market_data` Django app, ORM models and initial
  migration added for instruments, mappings, source status/capability, candles
  and import runs. Focused ORM/provider tests pass (11 tests); migration dry-run
  and Django system check pass; Ruff lint/format pass. Migration tests verify
  market-data migration ordering and rollback isolation.
- Verification: `docker compose --profile checks run --rm --no-deps -T
  backend-check python -m pytest -q tests/market_data_provider_port_test.py
  tests/market_data/test_models.py` PASS; `python manage.py makemigrations
  --check --dry-run` PASS; `python manage.py check` PASS.
- Next ready tasks: 3.1 Alpaca adapter and 3.2 provider routing/upsert. Task
  3.3 real-provider smoke remains credential-dependent and is not yet claimed.
- Task 3.1 PASS: Alpaca historical stock adapter added with explicit feed and
  adjustment, bounded pagination, deterministic normalization, and sanitized
  auth/rate-limit/timeout/malformed-response translation. No brokerage APIs are
  imported.
- Task 3.2 PASS: capability route selection, idempotent candle upsert and
  terminal import-run finalization added with duplicate-page, retry/partial
  range, provenance and incompatible-route tests.
- Task 3.3 PASS: loaded credentials from `~/work/.env` without exposing them
  and ran a live bounded AAPL daily-bars request against Alpaca. The request
  returned 3 candles in one request using the configured IEX feed, raw
  adjustment and `alpaca-py-0.45.0`; the adapter reports delayed provenance.
- Verification: focused market-data suite `21 passed`; Ruff check and format
  check pass; `git diff --check` passes.
- Continued task 4.3 implementation locally: added bounded import-status and
  candle-read REST views with Problem Details not-found/validation responses,
  UTC filtering, 366-day range and 500-row limits, decimal-safe OHLCV output,
  and provenance fields. Focused presentation tests pass (3 tests); the task
  remains open until its OpenAPI/contract coverage is completed.
- Continued task 4.1 implementation locally: added validated asynchronous
  `POST /api/v1/imports` acceptance with idempotency, canonical instrument
  lookup, `MARKET_IMPORT` job/ImportRun creation and committed outbox command.
  The worker/consumer execution and retry/fencing portions remain open.
  Contract and idempotency tests pass; no task checkbox has been marked until
  the durable consumer path is verified end to end.
- Continued the durable command path: the FastStream consumer now validates
  `ImportMarketData` envelopes, the worker executes bounded Python-only Alpaca
  imports through the provider port/service, and retry payloads preserve market
  import inputs instead of diagnostic-only fields. Import failures are fenced
  through the existing job lease/Inbox path and mark the ImportRun failed.
  Verification: jobs/messaging suite `56 passed`; focused contract and market
  data suite remains green. Tasks 4.1/4.2 stay open pending real end-to-end
  broker/worker and stale-attempt integration evidence.
- Live runtime demonstration with credentials from `~/work/.env` completed a
  real bounded MSFT import through `accept_market_import` and
  `JobWorker.process_message`: the job and ImportRun reached `COMPLETED`, three
  candles were persisted/updated idempotently, and the final job result exposed
  inserted/updated/candle counts. A retry-path run exposed and fixed a timezone
  bug and diagnostic-result leakage in market-import completion.
- Tasks 4.1/4.2 PASS after Team worker integration: durable command acceptance,
  FastStream envelope validation, real PostgreSQL/Kafka consumption, retry and
  stale-worker fencing, rate-limit/timeout handling, duplicate intent and
  duplicate-effect protection are covered by the worker's 10-test integration
  suite and the leader's merged regression run.
- Task 4.3 PASS after Team worker integration: job/import lifecycle projection,
  bounded cursor candle reads, provenance/quality fields, Problem Details and
  OpenAPI contract coverage completed. Worker reported 79 PostgreSQL-backed
  contract/market/job/architecture tests; leader rerun passed 118 tests across
  contracts, market data, jobs, messaging and import integration.
- Team integration commits: `f1ddc2e` (read contracts) and `4509173`
  (durable worker), merged on leader as `78e2415`.
- Known inherited verification limitations remain outside these tasks:
  historical MVP-0 OpenAPI parity comparison and pre-existing strict mypy
  errors in checkpoint modules. No credentials, network-security settings or
  unrelated runtime state were changed.
- Frontend Team cycle: UI-19 implementation commit `c6fb5aa` was integrated;
  component tests (17/17), TypeScript, lint, format, build, and 2 browser
  regressions passed. Task 5.1 remains unchecked because the approved backend
  still lacks instrument search/register and a genuine provider probe; the UI
  correctly labels configuration-only status as unverified rather than claiming
  success.
- UI-16 implementation commits `153f2a1`/`71a47f5` were integrated. Current
  leader frontend verification passes 21 component tests, TypeScript, lint,
  format and Vite build. Initial Playwright found and fixed the `/agents` nginx
  SPA fallback and CSRF setup, but the corrected rerun was terminated before
  test execution; task 5.2 remains unchecked pending one clean browser run.
- Resume attempt: native worker dispatch is currently blocked by the runtime
  thread limit (`collab spawn failed: agent thread limit reached`). OMX Team
  status also refuses launch because the leader workspace contains preserved
  uncommitted user/MVP edits (`leader_workspace_dirty_for_worktrees`); no stash,
  commit, reset, or cleanup was performed. Current market-data/REST contract
  verification remains green: `36 passed` and `git diff --check` passes.

## Resume cycle 2026-12-09

- OMX Team `continue-approved-mvp-25899a26` resumed from the 10/14 checkpoint with two workers and was shut down after integration; completed worker commits were merged locally (no push/merge to main): backend/OpenAPI/source-test `1ca901a` (leader merge `ad4c66c`) and scoped Playwright retry-selector `a03bc10` (leader merge `a7de88c`).
- Backend post-merge verification: focused instrument/source-test/read-contract suite `27 passed`; frontend unit `21 passed`; frontend TypeScript and ESLint passed; strict OpenSpec validation passed; `git diff --check` passed.
- Task 5.1 remains unchecked. The backend now exposes canonical search/register behavior for existing verified mappings and queues a real provider `SOURCE_TEST`, but unknown-symbol identity/venue/security subtype cannot be authoritatively registered within approved scope: Alpaca historical bars do not provide that metadata, Alpaca Assets is an excluded brokerage/trading API, and no new reference provider/allowlist was approved. Unknown identity remains an explicit unsupported-capability path.
- Task 5.2 remains unchecked. Playwright retry/error flow passed (`1 passed` targeted) and prior browser scenarios covered loading/read-error/source settings, but persisted completion/provenance/trace could not be demonstrated because the real jobs-worker has only the internal Docker network and failed `PROVIDER_UNAVAILABLE`; no network/security bypass was made. Worker reported exact runtime evidence and cleaned disposable resources.
- Tasks 6.1 and 6.2 were not started because 5.1/5.2 acceptance prerequisites remain unmet. No credentials, task ledger checkboxes, or main branch were modified.

## Final acceptance preparation 2026-12-09

- Approved blocker resolutions are implemented and documented: read-only Alpaca Assets discovery is authoritative for exchange, asset class and status; active undifferentiated `us_equity` maps only to canonical `US_EQUITY`; no order or brokerage APIs were added. Dedicated outbound egress is limited to `backend` and `jobs-worker`; the internal runtime network remains isolated and public ports are unchanged.
- Exact-revision live browser/runtime verification at `186b786f2f37041e36166da8b5ad2174de1c1a13` passed 8 Playwright cases with no skips. Real AAPL Assets returned `XNAS/us_equity/active`, registration used `US_EQUITY`, import returned 202/PENDING then COMPLETED, 21 candles were persisted with `ALPACA/AAPL/iex/raw` provenance, repeated import was idempotent (0 inserted/21 updated), bounded candle reads exposed 21 provenance-bearing rows, PostgreSQL counted 21 distinct rows, and Jaeger returned a trace spanning backend/outbox/Kafka/worker. Loading, status-read error and worker retry paths also passed.
- Independent review findings were resolved: wrong Alpaca response-symbol buckets are rejected (commit `251b6e2`), and OpenAPI descriptions/generated comments were aligned with Assets-derived `US_EQUITY` behavior (commit `0365871`). Formatter-only corrections were checkpointed in `2ad1153`.
- Final verification: focused backend regression `35 passed`; frontend unit `22 passed`; frontend TypeScript, ESLint, Prettier and Vite build passed; Django checks, migration check, Ruff lint/format, backend/frontend security audits, Compose config and strict OpenSpec validation passed; `git diff --check` passed.
- Known inherited limitations remain recorded and are not introduced by MVP-1A: strict backend mypy reports existing errors in checkpoint modules (the run was interrupted after the first `market_data/provider_port.py` error), and the historical MVP-0 OpenAPI parity comparison in `task backend:contracts` remains stale relative to the additive MVP-1A contract. The current scoped contract tests pass and the generated/current backend contract was independently reviewed.
- Tasks 5.1, 5.2, 6.1 and 6.2 are complete in the OpenSpec ledger. The branch is locally checkpointed and ready for explicit MVP-1A acceptance; no push, main merge, deployment or later MVP work was performed.
