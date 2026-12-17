# Tasks

## 1. 2A Catalog and watchlist

- [x] 1.1 Add additive watchlist/settings models and migrations with unique instrument ownership, monitor modes, indexes, and safe defaults; verify `python manage.py makemigrations --check` and migration tests.
- [x] 1.2 Add bounded local instrument catalog, provider-search handoff, and watchlist REST serializers/views with idempotent duplicate handling; verify contract tests for empty, duplicate, delete-only-entry, and validation cases.
- [x] 1.3 Add watchlist read-side selectors for latest persisted candle, comparable change, RSI/RVOL, freshness, and latest analysis without N+1/provider calls; verify query-count and missing-data tests.
- [x] 1.4 Add Watchlist UI with local search, explicit provider search, registration, pagination, monitoring mode, delete confirmation, and loading/empty/error states; verify React tests and a Playwright flow with no automatic jobs.

## 2. 2B Terminal and read-side analysis

- [x] 2.1 Extend candle reads with stable time pagination, 500-item defaults, provenance, coverage, stale/empty/truncated metadata, and compatible legacy fields; verify REST contract tests at page boundaries.
- [x] 2.2 Add side-effect-free bounded indicator preview and paired-series read payloads using the existing deterministic registry; verify no Job, snapshot, provider, or LLM side effects and warmup/insufficient behavior.
- [x] 2.3 Add terminal history/snapshot read selectors and preserve exact saved evidence semantics; verify snapshot immutability and missing-paired-snapshot tests.
- [x] 2.4 Add the two-series Terminal UI with chart panes, layers, values comparison, source/freshness states, current/snapshot toggle, pagination, and separate manual actions; verify component tests and Playwright coverage.

## 3. 2C Configuration and manual analyses

- [x] 3.1 Add configuration endpoint payloads for Intraday/Swing presets, capabilities, indicator bounds, and current persisted settings; verify both preset contract cases.
- [x] 3.2 Add validated settings GET/PATCH behavior for presets, intervals, ranges, layers, and last instrument without secrets or job side effects; verify persistence, rejection, and immutability tests.
- [x] 3.3 Extend manual technical/AI/full analysis inputs to accept the paired configuration while reusing existing jobs, budgets, idempotency, provenance, and compatible technical evidence; verify technical-without-LLM and AI-on-demand integration tests.
- [x] 3.4 Add Analysis Configuration and Settings UI with editable presets, independent series controls, indicator parameters, AI read-only budget information, save/discard, and unsaved-change/error states; verify React and Playwright flows.

## 4. 2D Dashboard and integration

- [x] 4.1 Add dashboard aggregate service and REST contract for watchlist, analyses today, stale data, known AI cost, recent analyses, active jobs, and errors; verify populated/empty/error cases and bounded query behavior.
- [x] 4.2 Add Dashboard UI and navigation integration for dashboard, watchlist, terminal, configuration, and settings while preserving MVP-1 monitoring/source/system screens; verify accessible navigation and side-effect-free refresh.
- [x] 4.3 Update canonical OpenAPI and generated TypeScript client/types for all MVP-2 contracts; verify schema/client parity checks.
- [x] 4.4 Add end-to-end integration coverage for the 2A–2D journey, including restart persistence, no automatic LLM/provider calls, snapshot immutability, stale/empty/error states, and existing MVP-1 regression checks.
- [x] 4.5 Performance evidence waived by explicit user direction; no benchmark pass is claimed.

## Workflow follow-up

- Validate and review the completed OpenSpec change, then sync/archive it after acceptance.
- Commit only scoped MVP-2 product and OpenSpec artifacts, push `mvp-2`, and prepare one non-draft PR to `main`; do not merge or deploy automatically.
