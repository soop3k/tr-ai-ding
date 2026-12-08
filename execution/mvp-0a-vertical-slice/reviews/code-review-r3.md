# MVP-0A independent code review — final targeted re-review

Revision reviewed: current uncommitted workspace, with base `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`. There is no immutable current revision because the MVP-0A implementation remains uncommitted. Review is read-only.

## Verdict

**BLOCKED.** The corrected runtime paths have useful passing focused evidence, but QG-2 cannot pass because mandatory integrated checks are absent or not executable. Two current correctness gaps also remain: database health probing is not bounded, and the UI does not preserve an idempotency key when retrying a network-failed mutation intent.

## Prior finding dispositions

### MVP0A-CR-001 — RESOLVED

- Severity: BLOCKER (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `frontend/src/main.tsx:125-130` normalizes the status response's `id` to `job_id`; `frontend/src/AppShell.test.tsx:145-161` covers a status response carrying `id`; the current `task frontend:unit` passed 10 tests and prior real-proxy E2E evidence passed with the job ID visible.

### MVP0A-CR-002 — RESOLVED

- Severity: BLOCKER (baseline); current disposition: INFORMATIONAL closure.
- Evidence: the current source still wires Jaeger/OTLP in `compose.yml`, HTTP/outbox/Kafka/worker/Flow spans in `backend/telemetry`, `backend/messaging`, `backend/jobs/worker.py`, and `backend/diagnostics/flow.py`. Prior r2 live Jaeger evidence showed the required correlated span chain; the current flow edit only scopes the Flow span around the kickoff call. No regression was found in the focused telemetry tests.
- Evidence gap retained: no fresh current-workspace mutation trace was collected during this read-only review.

### MVP0A-CR-004 — RESOLVED

- Severity: REQUIRED_BEFORE_RELEASE (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `tasks/frontend.yml:18` uses a writable copied Vitest configuration path. The exact configured `task frontend:unit` passed: 1 file, 10 tests.

### MVP0A-CR-005 — RESOLVED with an informational limitation

- Severity: BLOCKER (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `backend/messaging/consumer.py:80-101` validates the strict envelope, records a bounded process-local counter, logs only sanitized delivery metadata, ACKs the invalid record, and leaves worker exceptions unacknowledged. `backend/tests/messaging/test_adapters.py:135-178` covers counting and malformed-followed-by-valid delivery. Current `task backend:unit` passed 28 tests.
- Limitation: `INVALID_COMMAND_METRIC` is a log field/process-local accessor, not an exported metrics backend. The code documents this as a temporary limitation. The required counter is present and bounded; no claim is made that Prometheus/OTel metrics are delivered in MVP-0A.

### MVP0A-CR-006 — RESOLVED at backend aggregate level; frontend detail remains open as CR-008

- Severity: REQUIRED_BEFORE_RELEASE (baseline); current disposition: INFORMATIONAL closure for the false-green backend defect.
- Evidence: `backend/config/health.py:74-105` reports API, database, Kafka, and telemetry states and returns `DEGRADED`/`UNKNOWN` instead of unconditional `UP`; `backend/tests/jobs/test_diagnostic_jobs.py:16-43` covers DOWN and UNKNOWN aggregation. The frontend now consumes the aggregate response (`frontend/src/main.tsx:39-44,258-325`), so the prior hard-coded `API UNKNOWN` defect is closed.

### MVP0A-CR-007 — RESOLVED

- Severity: REQUIRED_BEFORE_RELEASE (baseline); current disposition: INFORMATIONAL closure.
- Evidence: `backend/messaging/consumer.py:113-119` uses `group_id="traiding.system.diagnostics.v1"`, matching `specification/mvp-0/KAFKA_EVENTS.md:2`; `backend/tests/messaging/test_adapters.py:181-200` asserts the registration value.

## Current findings

### MVP0A-CR-003 — Mandatory integrated acceptance evidence remains unavailable

- Severity: **BLOCKER**.
- Disposition: **BLOCKER**; owner: parent/integration; deadline: before QG-2/current MVP-0A release.
- Requirement: OpenSpec task `5.1`, stage-A A-AC03/A-AC06/A-AC07/A-AC08, and `specification/mvp-0/TESTING.md:2,28,35` require real integration/Testcontainers, coverage thresholds, strict checks, security audits, and acceptance evidence.
- Current evidence:
  - `task backend:integration` collected 6 tests but selected 0 (`6 deselected`) and exited 5; no integration check ran.
  - `task backend:coverage` exited 4 because pytest does not recognize `--cov`; `pytest-cov` is not installed in the check image.
  - `task backend:types` exited 1 because `mypy` is not installed.
  - `task backend:contracts` collected 6 tests but selected 0 and exited 5; no backend contract test ran.
  - The configured `task backend:lint` exited 2 because Ruff attempted to write `/workspace/backend/.ruff_cache` on the read-only source mount. A separately cache-directed Ruff command is not evidence that the configured runner is repaired.
  - Prior security evidence still records both native dependency audits blocked by PyPI/npm advisory-endpoint DNS; no refreshed clean audit exists.
- Impact: focused unit/BDD/browser evidence cannot establish the mandatory real-boundary, coverage, type, contract, lint, or dependency-security acceptance of the integrated slice. This is an evidence gate block, not a claim that every absent check hides a product defect.
- Minimal fix: install/configure the required native check dependencies and actual integration/contract tests in the check image, repair writable cache handling in the configured runner, run the exact mandatory commands at the current integrated workspace, and record every result. Keep the gate BLOCKED for any missing or failing mandatory result.

### MVP0A-CR-008 — Frontend health collapses component health into an API badge

- Severity: **MEDIUM**.
- Disposition: **REQUIRED_BEFORE_RELEASE**; owner: frontend/UI implementation; deadline: before QG-2/current MVP-0A release.
- Requirement: `specification/mvp-0/REST_API.md:21-22` defines component health details, and `specification/mvp-0/ui/UI-00-system-diagnostics/SPEC.md:5` requires REST API, PostgreSQL, Kafka, Worker, Outbox, and Telemetry status cards with timestamp/detail.
- Evidence: `frontend/src/main.tsx:30-44` types and consumes only `{ status?: string }`; `frontend/src/main.tsx:258-325` renders only one aggregate `API ...` badge. It ignores `components`, `checked_at`, and `detail`. The frontend tests at `frontend/src/AppShell.test.tsx:74-104` mock only `{status}` and therefore cannot catch this omission.
- Impact: when the backend correctly reports Kafka/database DOWN as `DEGRADED`, the UI gives no indication which dependency is failing or when it was checked. Operators cannot use the diagnostic screen to distinguish a healthy API from a broken job path, and the approved component-health UI contract is not delivered.
- Minimal fix: consume the component array and render the approved component states/timestamps/details (or explicitly narrow and approve the MVP-0A UI contract); add a test with a degraded Kafka component asserting that its detail is visible.

### MVP0A-CR-009 — Database health probe is not bounded

- Severity: **MEDIUM**.
- Disposition: **REQUIRED_BEFORE_RELEASE**; owner: backend/config; deadline: before QG-2/current MVP-0A release.
- Requirement: `specification/mvp-0/REST_API.md:22` requires a health endpoint with a time-limited probe that does not block on a long network operation.
- Evidence: `backend/config/health.py:16-24` calls `connection.ensure_connection()` with no health-specific timeout. `backend/config/settings.py:48-64` configures the PostgreSQL connection without `OPTIONS.connect_timeout`. A stalled/unreachable PostgreSQL TCP connection can therefore make `/api/v1/system/health` wait on the driver/default socket behavior, unlike the explicit 0.25-second Kafka/telemetry probes at `health.py:38-48`.
- Impact: the endpoint intended to report dependency failure can itself hang, causing proxy/UI health polling to stall and obscuring the true dependency state.
- Minimal fix: use a bounded health-specific DB connection/probe (or configured driver connect timeout), and add a test that simulates a stalled/failed DB probe and verifies a prompt DOWN response.

### MVP0A-CR-010 — UI does not preserve idempotency across a network-failed mutation intent

- Severity: **MEDIUM**.
- Disposition: **REQUIRED_BEFORE_RELEASE**; owner: frontend implementation; deadline: before QG-2/current MVP-0A release.
- Requirement: `specification/mvp-0/REST_API.md:16` requires the UI to generate one `Idempotency-Key` per intent and retain it when a network error occurs.
- Evidence: `frontend/src/main.tsx:78-98` calls `makeIdempotencyKey()` inside every `createDiagnostic()` invocation. `runDiagnostic()` catches any create failure at `main.tsx:162-171`, and the Retry button invokes `runDiagnostic()` again at `main.tsx:242-252`; no key is stored in state/ref. If the POST commits but its response is lost, clicking Retry submits a new key and can create a second job.
- Impact: a transient response/network failure can duplicate a user-requested diagnostic job, violating the API idempotency contract and making the UI's retry behavior unsafe at the exact failure boundary the contract addresses.
- Minimal fix: store the generated key for the active submission intent and reuse it on network retry; clear it only after a definitive accepted/conflict response or a new explicit user intent. Add a test that rejects the first POST and asserts the retry sends the same header.

## Positive current-revision evidence

- `git diff --check`: PASS.
- `docker compose -f compose.yml config --quiet`: PASS.
- `task frontend:unit`: PASS, 10 tests.
- `task frontend:types`, `task frontend:lint`, `task frontend:format-check`, `task frontend:build`: PASS.
- `task frontend:contracts`: PASS.
- `task backend:unit`: PASS, 28 tests (only expected read-only pytest-cache warnings).
- `task backend:bdd`: PASS, 6 scenarios.
- `task backend:django-check`: PASS.
- `task backend:migration-check`: PASS.
- Digest-qualified base image references were verified in Compose and Dockerfiles; no mutable external base-image tag was found in the reviewed files.

## Evidence boundary

This report does not re-review security ownership findings except where the missing dependency-audit evidence blocks the integrated quality gate. No production code, test code, configuration, or prior report was edited by this review. Parent owns consolidation and the final QG-2 gate verdict.
