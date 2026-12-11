# MVP-1 execution progress

## Scope and branch

- Requested scope: full MVP-1, delivered through dependency-gated increments 1A–1E.
- Current branch: `mvp-1a-market-import`.
- Base revision: `c92eda6` (MVP-0 branch with latest `origin/main` MVP-1 specification merged).
- MVP-0 evidence and seven-day observability retention are preserved; no completed PoC is reopened.

## Plan

| ID | Dependency | State | Next action |
|---|---|---|---|
| 1A | accepted MVP-0 | ACCEPTED | Continue to 1B after explicit scope approval |
| 1B | accepted 1A | ACCEPTED WITH LIMITATION | Promtail runtime isolation failure remains documented |
| 1C | accepted 1B | ACCEPTED | Existing technical analysis runtime evidence reused |
| 1D | accepted 1C | ACCEPTED | Live-model smoke passed; user approved |
| 1E | accepted 1D | PENDING | Prepare OpenSpec scope for approval |

## 1A approval record

- OpenSpec change: `openspec/changes/mvp-1a-market-import/`.
- Artifacts: proposal, two capability specs, design, tasks.
- Validation: `openspec validate mvp-1a-market-import --type change --strict --no-interactive` — PASS.
- Approval: explicit scope-and-plan approval received in-thread; implementation proceeded on this branch.

## 1A implementation evidence

- Domain: canonical instruments, provider mappings/status, candles, import runs, additive migrations `0001`–`0003`; migration drift check PASS and live migration state reports no pending migrations.
- Provider: Yahoo Chart adapter with typed errors, identity/venue validation, streaming 2 MiB response cap, 5,000-candle cap, OHLC/timestamp/close-time validation, and provider provenance.
- Execution: `MARKET_IMPORT` and `SOURCE_TEST` use the existing outbox/Kafka worker path on `market.commands`; fenced persistence, durable steps, retries, safe errors, coverage, missing-count/issues, and idempotent alternate-key replay are implemented.
- REST/UI: source, instrument, import, candle, job-step, and import-detail endpoints; generated client is synchronized; UI-19 source-data and UI-16 execution-monitor modules are integrated. Running-stack route smoke: `/agents`, `/settings/sources`, `/api/v1/sources`, and `/api/v1/system/health` all returned 200.
- Checks: backend format/lint/types/Django/migration/unit/contract PASS; frontend contracts/types/unit/build PASS. Unit: 54 passed; frontend unit: 19 passed.
- Reviews: independent code and security reviewers completed targeted correction reviews; both report no remaining material blockers.

## Actual remaining limitation

- Resolved runtime prerequisite: the Compose `runtime` network is intentionally internal, so provider-calling services now also attach to a dedicated non-internal `egress` network. The runtime network and seven-day observability retention remain unchanged.
- Fresh verification: both backend and worker resolve `query1.finance.yahoo.com`; backend HTTPS returned `200 application/json`; one real import completed through the running stack with 6 persisted candles, durable job status `COMPLETED`, actual coverage, and trace ID `69f10eca2b20a80d8b38e9f7d53709d7`.

## Constraints

- Reuse existing Job Registry, outbox/inbox, Kafka/FastStream, CrewAI Flow, REST, generated client, and modular UI.
- No replacement job infrastructure, speculative test harness, duplicate observability verification, or retention-policy change.
- 1A uses one provider and no LLM credentials; 1B–1E remain dependency-gated.

## Resume evidence — 2026-12-08

- Provider verification: `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest tests/market_data/test_provider.py -m unit` — 6 passed. The cases cover valid normalization, empty data, malformed OHLC, timeout, rate limit, and unsupported interval.
- Frontend setup correction: registered `@testing-library/jest-dom/vitest` in the Vitest setup. Typecheck and production build pass; the full frontend unit run reports 19 passing tests plus 3 failures from pending 1B-oriented source-data tests (provider search/capability/detail UI not in 1A scope). Those user changes were preserved and not implemented as part of 1A.
- Fresh runtime smoke: rebuilt backend/worker/frontend images and ran a real `AAPL` daily import through Compose, Yahoo, PostgreSQL, Kafka/FastStream, Flow, REST, and UI routes. Job `fe47b282-89c2-4e7b-81ea-66c69d2c4ecd` returned 202 then `COMPLETED`; 6 persisted candles, actual coverage, one completed Python step, one execution attempt, trace `980ef6c622b94b96b8cd2cadd4e9a053`, correlation `6554dfa7-094c-4f73-9c05-7e0448a85d04`, and all system health components UP were observed. No LLM credentials or calls are used by the 1A path.
- OpenSpec `mvp-1a-market-import` is now 11/11 tasks complete. The next action is explicit approval to cross the 1A→1B boundary; `mvp-1b-market-capabilities` remains 0/11 and was not started.

## 1B approval and delegation record

- Approval: explicit product approval received in-thread to cross from 1A to 1B.
- Backend implementation: delegated to `backend_developer` agent `01a2577f-8de2-7d81-bed0-bafcdc1d6878`.
- Frontend implementation: delegated to `frontend_developer` agent `01a2577f-8f55-7371-9c82-e41f46f71d74`.
- Ownership: backend agent owns `backend/` and OpenAPI source files; frontend agent owns `frontend/`. Neither agent may commit, push, switch branches, spawn agents, or approve gates.

## Consolidated 1B verification — 2026-12-11

- Current checkout: `mvp-1` at base `dce80a2` plus uncommitted changes. Sole active ledger: `mvp-1b-provider-and-job-history`; the earlier Yahoo-based 1B proposal is superseded. The historical 1A record above is unchanged.
- Fresh Compose check images: built. Backend unit/contract/architecture: 271 passed; focused market-data service tests: 4 passed; Ruff, mypy, Django system, migration-drift, generated contract and dependency audits passed. Frontend: 47 unit/component tests; build, lint and format passed.
- Real isolated BDD: 10 passed. Playwright after selector repair: 10 passed, 2 live-provider cases skipped in the intentionally uncredentialed runner. Guarded market-import worker integration rerun: 12 passed. Initial full integration had 37 passes and 6 failures; all five market-worker test failures passed on rerun after fixture correction.
- Guarded live Alpaca IEX smoke through a fresh loopback-only Compose project: source test UP; IBM/XNYS/USD identity verified; quote carried IEX and stale/as-of provenance; unsupported fundamentals returned 422. Three closed Dec 4/7/8 daily bars were inserted with verified session coverage, no gaps and one provider request. Same-key replay returned the same job. Fresh-key repeat preserved the three rows, made no provider request, and reported verified `NOT_FETCHED`. Both jobs reopened through history. Initial import job `2507086b-3889-43ac-96e6-efad819ba970`, trace `3523925636ca85e9e19d4d55d825cdd7`; repeat job `37798293-96cd-4a2b-a4e9-19d76c556326`, trace `2ba0ff9f2f369752599e258f752caa23`. Twelve Data was optional and not configured. Smoke stack down; no deployment or trace-export claim.
- Status: 7/8 verified, not accepted. The remaining full verification task is blocked on actual Promtail allowlist behavior: a synthetic marker from another Compose project reached the fresh Loki despite the project relabel rule. No application logs or retention policies were changed in the test. Do not waive the negative assertion or advance to 1C.

- Subsequent user decision: remove the single failing Promtail runtime test and continue MVP-1 with targeted verification only. The runtime test and its exclusive fixture/import were removed; the static allowlist and retention tests and deployed configuration were left unchanged. This removal does not resolve or invalidate the observed cross-project ingestion failure, and it is not a runtime isolation pass.
- Independent follow-up review found no material issues in the instrument-change request guard, Alpaca SIP eligibility check, or Twelve Data unknown timestamp handling. Existing combined-run coverage reached 88.35% without an all-green combined run; the affected market-worker, technical migration-isolation, and Kafka-recovery checks passed targeted follow-ups. No new full-suite or coverage run was needed for the test deletion. Task 1.8 is closed with the explicitly accepted Promtail test exception, not a claim that runtime log isolation is fixed.

## 1C — technical analysis accepted

- The existing isolated Playwright run on 2026-12-11 passed all three technical-analysis scenarios: real manual SMA with persisted result and snapshot, changed parameters preserving prior evidence, and typed insufficient data.
- The existing seven-case mixed follow-up passed after the migration-isolation fix, including all three technical BDD scenarios and both technical-worker integration cases. The 1C OpenSpec ledger already records 7/7; these results were reused rather than rerun. No VPS deployment is claimed.
- The user explicitly accepted 1C in-thread on 2026-12-11. The next increment is 1D; this is not final MVP-1 acceptance or authorization to deploy, merge, or make paid LLM calls.

## 1D — scope approved

- The user explicitly approved implementation of `mvp-1d-ai-and-full-analysis` in-thread. Paid model calls and deployment remain unauthorized.
- OMX Team launch rejected the dirty leader checkout (`leader_workspace_dirty_for_worktrees / commit_or_stash_before_omx_team`). The checkout was preserved. Native fallback was assigned for OpenSpec tasks 1.1 (budget), 1.2 (adapter/routing) and 2.1 (immutable evidence).
- Task 1.1: guarded PostgreSQL `tests/llm/test_budget.py` passed (5 tests); atomic daily/monthly contention, replay and conservative settlement are covered. No paid calls.
- Task 1.2: rebuilt the backend check image successfully with pinned LiteLLM 1.113.2 and the compatible dateutil pin 2.9.0.post0; `pip check` passed. The final focused router/LiteLLM run passed 11 tests (native single-role Crew with injected transport and guarded mock-HTTP calls); the unchanged nearby calendar/import cases passed 19 tests. This is not a real-provider or full-Flow run.
- Task 2.1: guarded immutable evidence/persistence run passed 14 tests including a real PostgreSQL fenced checkpoint. Scoped mypy/Ruff and analysis/LLM migration-drift checks passed. Actual shared-quota acquisition and full native Flow joining are verified under task 2.2, not by these adapter tests.
- Task 2.2: focused PostgreSQL/Kafka worker checks passed for full analysis with a concurrent branch barrier, checkpoint-only retry and synthesis, in-flight cancellation with retained charge, AI-only reuse of the exact 1C snapshot without recalculation, and acquisition of only one verified missing XNYS range (with a no-fetch repeat). CrewAI ran natively with a stubbed model transport, not a live vendor. Existing analysis/market job lane and consumer were reused. Scoped Ruff and Django migration-drift checks passed.
- Task 2.3: 38 scoped AI/technical analysis, job history and cancellation REST cases passed. Ruff, canonical OpenAPI parity and generated TypeScript parity passed. Strict mypy for the integrated new runtime is still pending (this lane's bounded attempt timed out; no pass claimed).
- Task 2.2 follow-up: all seven AI worker integration tests passed on isolated PostgreSQL/Kafka, including checkpoint reuse, concurrent branches, idempotency, cancellation, no automatic retry after a terminal sibling failure, and no publication after invalid synthesis. The existing Kafka consumer registration is reused; no new consumer/poison lane was introduced.
- Task 3.1 browser follow-up: fixed legacy `US_EQUITY` normalization at the analysis read boundary after both modes failed during evidence capture. On the corrected isolated stack, Playwright passed both persisted AI-only and full analysis journeys, including synthesis and three accounted usage rows per run. The separate insufficient-technical-evidence browser case also passed and did not enqueue AI. The only model transport was the disposable fixture, not a live vendor. Frontend: 51 unit/component tests; typecheck, lint, formatting, build, and dependency audit passed.
- Task 3.2 review and targeted checks: independent review and follow-up confirmed the fixes for unavailable credential/default-role admission, terminal mixed-branch failure, escaped unsafe model text, retention of jobs linked to evidence or accounting, and suppression of model dispatch for all-null indicators. Retention regression passed for both failed and completed AI jobs and the existing technical-job case. Expired-worker reservations continue to hold both budgets and display no known cost; they are not automatically reconciled or moved to the uncertain balance.
- Task 3.3 remains open: no real model call, deployment, or spend was authorized. The disposable fixture is not live-provider acceptance. Do not start 1E before 1D acceptance.
- Task 3.2 verification follow-up: 13 affected BDD/REST/LiteLLM cases passed, including explicit subset, budget denial without disabling Python analysis, and an all-null pivot with no model usage. Strict mypy passed across 103 source files after the type fixes. Ruff lint/format, both dependency audits, Compose config, and strict OpenSpec validation passed; preserved the earlier migration and generated-contract results. Acceptance coverage on this revision remains unverified; no full regression or coverage pass is claimed.
- User accepted the delivered and demonstrated MVP-1D work on 2026-12-11. The acceptance followed a report explicitly listing current-revision coverage and the authorized live-model smoke as open. No waiver of those checks, authorization to spend or deploy, or approval to start 1E was stated.
- Task 3.2 acceptance-coverage attempt: the first `task backend:coverage` stopped at collection because the two persistence test modules shared a basename. Renamed only the MVP-1D test module; the corrected combined run completed with 373 passed, 2 failed and 14 deselected. It measured 89.73% overall (80% threshold), 241/260 lines (92.69%) in the MVP-1D evidence/report domain, and 827/921 lines (89.79%) across its admission, capture, Flow, persistence, budget and router use cases. The run did not satisfy the 90% use-case requirement or pass end-to-end.
- The two failures still rejected invalid CSRF requests (HTTP 403) but returned HTML after an earlier test temporarily overrode Django settings. Moved the existing Problem Details failure handler from a URL-import side effect to Django settings; both affected contracts passed in the targeted follow-up. Also verified that unknown instruments and overrides for unselected roles enqueue no work. These are targeted follow-ups, not a clean combined run or recomputed acceptance coverage. No dev or test stack remains; the unrelated Guacamole project was left running.
- User approved lowering MVP-1 application/use-case line coverage to 80%. Domain line coverage remains 90% and overall backend coverage remains 80%; historical MVP-0 criteria are unchanged. The previously measured 89.79% use-case result exceeds the revised threshold. The recorded combined-run failures and targeted fixes remain distinct evidence; no new all-green combined run or live-model smoke is claimed.
- Task 3.2 closed using the measured coverage under the updated thresholds, the targeted passes for both failed CSRF cases, and the existing integration, BDD, browser, static, security and independent review evidence. No all-green combined rerun is claimed. Task 3.3 remains the sole open item: the live smoke needs an authorized runtime, configured model route (credential provisioned outside chat), and an explicitly approved spending cap. Do not start 1E or publish the branch on this intermediate acceptance.
- Live-smoke authorization: local isolated stack on this machine, OpenAI `gpt-6-luna`, at most USD 1 per week. Keep news out of MVP-1 as planned. No OpenAI credential was found in the execution shell or checkout's ignored `.env`; no model request was sent. The existing app enforces daily/monthly caps, not a recurring weekly cap. A single isolated smoke may use a tighter run budget without adding weekly scheduling or changing the approved accounting scope.
- User replaced the weekly authorization with USD 1 per day for `gpt-6-luna`. Validated an ignored local route profile (`.omx/local/mvp-1d-luna-smoke.yaml`) with a USD 1 daily ceiling, an additional USD 1 monthly ceiling for this disposable smoke, and no fallback. The checked-in default stays disabled. No key was found; the profile was schema-validated only, no vendor compatibility or live run is claimed, and no spend occurred.
- First authorized live smoke on the local isolated PostgreSQL/Kafka runner: one `FULL_ANALYSIS` job `3e496803-bc79-4d08-8551-d8cc5cce6f10` (trace `3ccfb9cf060b8276d31bafd3c4e7ea22`) used synthetic closed candles and the real OpenAI transport. Technical and fundamental requests overlapped; both returned actual `gpt-6-luna` usage (781/374 and 1161/423 input/output tokens). The application accounted USD 0.00059270 total under the USD 1 daily cap. A response failed evidence/report validation (`LLM_OUTPUT_INVALID`); synthesis never dispatched and no full report was published. No fallback or automatic smoke retry; this is not live-smoke acceptance.
- Live-smoke follow-up (no model call): prompts now supply role-specific citation IDs and accepted missing-data IDs from the same rules as the validator, and tell the model to leave findings empty when no evidence is citable. Validation and output restrictions are unchanged. Two isolated PostgreSQL/Kafka fixture tests passed (parallel branches with retained checkpoint and invalid synthesis never published); Ruff lint/format passed. Live confirmation of the refined prompt remains open.
- Live-smoke retry **passed** with the clarified prompts and the real `gpt-6-luna` transport, using synthetic market inputs in the isolated local PostgreSQL/Kafka runner. Full job `61b31831-7e79-4499-947c-9c0c09cfd3a2` (trace `f6e3c308c92479dbfa87173bcf2983b5`) completed in one attempt. Verified from recorded spans of the model attempts that technical and fundamental overlapped and synthesis started after both finished. The full report, immutable snapshot and three usage rows were persisted and readable through REST during the run (run `8ae97fd1-22c6-4ac4-858c-cfe6e815844d`, snapshot `d74ba784-109e-4237-a4b0-132261c18a26`). Recorded usage: 3,719 input and 970 output tokens, USD 0.00085690 on the successful smoke and USD 0.00144960 cumulative across both attempts, under the USD 1 daily cap. Prior spend was carried into the isolated retry's budget. No further model calls were sent. Task 3.3 awaits product acceptance of the live-verified increment; MVP-1E was not started.
- User explicitly accepted live-verified MVP-1D after reviewing what was built and which indicators are supported. MVP-1D OpenSpec is complete (8/8). This is an intermediate increment acceptance, not final MVP-1 acceptance, and does not authorize implementation of a new MVP-1E plan, branch publication, merge, or deployment.
