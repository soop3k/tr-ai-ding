# MVP-0A independent code review — targeted re-review

Revision reviewed: `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2` plus the current uncommitted workspace correction files. The reviewed workspace remains uncommitted; the report therefore identifies the revision by this base SHA and the current worktree state.

## Verdict

**CHANGES_REQUIRED. Current-revision independent review verdict: FAIL.** CR-001, CR-002, and CR-004 are closed by current source and runnable evidence. CR-005's original poison-partition defect is fixed, but its mandatory invalid-message counter/durable-resolution contract is not complete. CR-003, CR-006, and CR-007 remain open.

## Prior finding dispositions

### MVP0A-CR-001 — RESOLVED

- Severity: BLOCKER (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `frontend/src/main.tsx:112` maps the status response's backend `id` to `job_id` before replacing state. `frontend/src/AppShell.test.tsx` covers polling, and the current configured `task frontend:e2e` passed against rebuilt services: `1 passed (9.4s)`, including the returned Job ID and checksum.
- Impact: the prior post-poll identifier loss is no longer reproducible in the reviewed path.

### MVP0A-CR-002 — RESOLVED

- Severity: BLOCKER (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `compose.yml:4-16` adds Jaeger with OTLP enabled; backend, publisher, and worker receive OTLP endpoints; `backend/config/settings.py:32-36` installs the OTel middleware; `backend/telemetry/runtime.py`, `middleware.py`, `propagation.py`, `messaging/consumer.py`, `jobs/worker.py`, `messaging/outbox.py`, and `diagnostics/flow.py` provide initialization, propagation, and spans.
- Current runtime evidence: an in-container Jaeger query for trace `6c41624e1248a2d0ed1c20bbaece23a6` returned `POST /api/v1/system/diagnostics/jobs`, `kafka.consume`, `worker.process`, and `diagnostic.flow` under one trace ID. The rebuilt current-stack `task frontend:e2e` also passed the real proxied diagnostic path.
- Impact: the previously absent production OTel/Jaeger path is implemented and demonstrated.

### MVP0A-CR-004 — RESOLVED

- Severity: REQUIRED_BEFORE_RELEASE (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `tasks/frontend.yml:16-17` copies Vitest configuration into the writable `node_modules/.cache` volume before execution. The exact configured `task frontend:unit` passed 7 tests, and `task frontend:types` passed.
- Impact: the prior EROFS failure in the configured frontend runner is fixed.

### MVP0A-CR-005 — PARTIALLY RESOLVED; BLOCKER REMAINS

- Severity: BLOCKER; current disposition: BLOCKER for the residual contract gap, owner: messaging implementation, deadline: before QG-2/current 0A release.
- Resolved evidence: `backend/messaging/consumer.py:59-86` strictly validates the envelope before UUID/business processing, logs only sanitized metadata, ACKs invalid records, and leaves worker/DB exceptions raised for redelivery. The current backend messaging tests include malformed-record followed by valid-record coverage; the focused backend run passed 24 tests.
- Residual evidence: `specification/mvp-0/KAFKA_EVENTS.md:17` also requires a counter and a sanitized invalid-message outcome after durable resolution. The current invalid branch only emits a logger warning and ACKs (`consumer.py:62-75`); it neither increments/exports a counter nor persists an invalid-message outcome. The Kafka offset is a durable resolution of the delivery, but the required counter/evidence path is absent.
- Impact: the original partition-poisoning behavior is closed, but invalid-message volume is not observable and the required contract is incomplete. Add a bounded counter and document/use the approved durable resolution (or persist a sanitized record if required by the chosen design), then add an assertion for it.

### MVP0A-CR-003 — OPEN

- Severity: BLOCKER; disposition: BLOCKER, owner: parent/integration, deadline: before QG-2/current 0A release.
- Evidence: the current browser E2E runner now passes one real SUCCESS flow, and the focused backend suite passes 24 tests. However, the execution evidence still does not demonstrate the full mandatory 0A matrix: coverage threshold output, Testcontainers atomicity/redelivery and Kafka failure checks, the broader required E2E scenarios, telemetry retention/cleanup, and refreshed dependency-audit evidence. `execution/mvp-0a-vertical-slice/tasks/security-corrections-result.md` explicitly records both dependency audits as BLOCKED by registry DNS.
- Impact: the corrected feature has meaningful runtime evidence, but the integrated revision still cannot claim all approved quality/acceptance checks or QG-2 PASS.
- Minimal fix: refresh the mandatory checks at this exact integrated worktree revision, record each result, and keep QG-2 blocked for any missing mandatory evidence.

### MVP0A-CR-006 — OPEN

- Severity: REQUIRED_BEFORE_RELEASE; disposition: REQUIRED_BEFORE_RELEASE, owner: backend/UI implementation, deadline: before QG-2/current 0A release.
- Evidence: `backend/config/health.py:34-47` still returns unconditional `status: UP` with only an `api` component. It does not probe or report Kafka, publisher, worker, outbox, or telemetry, despite `specification/mvp-0/REST_API.md:22` requiring truthful component states and no false green. The frontend still renders the health card as `API UNKNOWN` rather than consuming the health response.
- Impact: dependency failure can still be presented as a healthy API-only system, so operators cannot trust the diagnostic status surface.
- Minimal fix: implement bounded truthful component aggregation and render the returned health state; add an unavailable/degraded regression test.

### MVP0A-CR-007 — OPEN

- Severity: REQUIRED_BEFORE_RELEASE; disposition: REQUIRED_BEFORE_RELEASE, owner: messaging/contract owner, deadline: before QG-2/current 0A release.
- Evidence: `backend/messaging/consumer.py:92-95` still registers `group_id="worker-system-diagnostics"`. The normative contract at `specification/mvp-0/KAFKA_EVENTS.md:2` names `traiding.system.diagnostics.v1`, while its table at line 12 says `worker-system`; no current source or execution evidence reconciles the ambiguity.
- Impact: deployments/tools using the normative group can observe different offsets, and changing the group later can replay commands. Resolve the contract canonically, use that value in the subscriber, and test the registration.

## Current-revision checks

- `task frontend:unit`: PASS, 7 tests.
- `task frontend:types`: PASS.
- `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest tests/messaging tests/telemetry tests/jobs -q`: PASS, 24 tests (2 read-only pytest-cache warnings).
- `task frontend:e2e`: PASS, 1 real Playwright test against rebuilt Compose services, 9.4s.
- Compose config with review environment: PASS.
- Jaeger in-container trace query: PASS for the four correlated spans listed under CR-002.
- Dependency audits: BLOCKED by registry DNS, per retained correction evidence; no pass is claimed.

No new material runtime finding beyond the residual CR-005 contract gap was identified in the corrected frontend, telemetry, or malformed-envelope paths. No files other than this report were edited by this review.
