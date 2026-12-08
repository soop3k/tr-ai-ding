# MVP-0A independent code review — targeted re-review

Revision reviewed: current uncommitted workspace on 2026-12-07. The MVP-0A
tree remains uncommitted, so there is no immutable revision. Review is
read-only and covers the corrected component-health UI, idempotency retry,
bounded database probe, runner changes, current tests, and OpenSpec/stage-A
acceptance.

## Verdict

**BLOCKED.** The bounded database probe and idempotency-key retry correction
are confirmed by source and focused tests. The UI now consumes returned health
components, but the approved six-component health surface is still incomplete.
In addition, mandatory integrated/coverage evidence is still unavailable or
failing in the configured runners.

## Prior finding dispositions

### MVP0A-CR-008 — PARTIALLY RESOLVED; STILL OPEN

- Severity: MEDIUM; disposition: REQUIRED_BEFORE_RELEASE; owner: frontend and
  backend implementation; deadline: before QG-2/current MVP-0A release.
- Requirement: `specification/mvp-0/ui/UI-00-system-diagnostics/SPEC.md:5`
  requires six status cards: REST API, PostgreSQL, Kafka, Worker, Outbox, and
  Telemetry, each with status, timestamp, and detail. The health contract is
  also defined at `specification/mvp-0/REST_API.md:21-22` and in the OpenAPI
  Health schema.
- Corrected evidence: `frontend/src/main.tsx:30-44,338-353` now consumes
  `components`, `checked_at`, and `detail`; the component test at
  `frontend/src/AppShell.test.tsx:115-132` verifies degraded Kafka detail and
  timestamp.
- Remaining evidence: `backend/config/health.py:122-132` returns only `api`,
  `database`, `kafka`, and `telemetry`. There are no `worker` or `outbox`
  components for the UI to render, so the required six-card health surface is
  not delivered. The frontend’s generic mapping cannot compensate for missing
  runtime component data.
- Impact: operators still cannot see publisher/worker/outbox health on the
  approved diagnostics screen; a failure in those parts of the job path is
  invisible in the component-health UI.
- Minimal fix: expose truthful bounded Worker and Outbox component states (or
  obtain explicit scope approval for a narrower UI contract), then assert both
  cards and their status/detail/timestamp in the UI/API tests.

### MVP0A-CR-009 — RESOLVED

- Severity: MEDIUM baseline; current disposition: INFORMATIONAL closure.
- Evidence: `backend/config/health.py:20-36` temporarily applies
  `settings.HEALTH_DATABASE_CONNECT_TIMEOUT` before `ensure_connection()` and
  restores the prior setting. `backend/config/settings.py:70-77` validates a
  positive timeout. `backend/tests/jobs/test_diagnostic_jobs.py:47-64` checks
  the applied timeout, restoration, and prompt failure behavior under a stalled
  probe.
- Current test evidence: `task backend:unit` passed 29 tests.

### MVP0A-CR-010 — RESOLVED

- Severity: MEDIUM baseline; current disposition: INFORMATIONAL closure.
- Evidence: `frontend/src/main.tsx:121,175-186` retains the generated key in a
  ref across a network failure and clears it only after an accepted response or
  an HTTP/API response error. `frontend/src/AppShell.test.tsx:306-351` rejects
  the first POST and asserts that the retry sends the identical key.
- Current test evidence: `task frontend:unit` passed 12 tests.

## Current findings

### MVP0A-CR-003 — Mandatory integrated acceptance evidence remains unavailable

- Severity: **BLOCKER**.
- Disposition: **BLOCKER**; owner: parent/integration; deadline: before QG-2/current
  MVP-0A release.
- Requirement: OpenSpec task `5.1`, stage-A A-AC03/A-AC06/A-AC07/A-AC08, and
  `specification/mvp-0/TESTING.md` require applicable integration, contract,
  coverage, strict-check, security, Docker, BDD, and E2E evidence.
- Exact current evidence:
  - `task backend:integration` collected 6 tests, selected 0 (`6 deselected`),
    and exited 5.
  - `task backend:contracts` collected 6 tests, selected 0, and exited 5.
  - `task backend:coverage` exited 4 because pytest reported unrecognized
    `--cov` arguments. `backend/requirements/dev.in:3` declares `pytest-cov`,
    but `backend/requirements/dev.txt` contains no `pytest-cov`; the check image
    installs only the locked `dev.txt` (`backend/Dockerfile.check:4-5`).
  - The same lock drift leaves the declared `mypy` dependency from
    `backend/requirements/dev.in:9` absent from `backend/requirements/dev.txt`,
    so the configured type runner cannot be accepted as current mandatory
    evidence.
- Impact: focused unit/component tests do not establish the required real
  database/Kafka boundaries, backend contracts, or coverage threshold for the
  integrated slice. This is a mandatory evidence gate failure, independent of
  the passing focused tests.
- Minimal fix: add the missing integration/contract test implementations for
  the approved scope, regenerate and verify the native dependency lock, then
  run the exact configured mandatory commands at the integrated revision and
  record all results. Do not treat zero-selected tests or a failed coverage
  runner as passing evidence.

## Current positive evidence

- `git diff --check`: PASS.
- `task backend:unit`: PASS, 29 tests.
- `task frontend:unit`: PASS, 12 tests.
- Current component-health, bounded-DB, and idempotency retry focused tests are
  present and exercise the corrected paths.
- The runner changes correctly direct Ruff/Mypy/Vitest temporary files to
  writable locations in `tasks/backend.yml` and `tasks/frontend.yml`; this does
  not repair the missing locked dependencies or absent mandatory test markers.

## Evidence boundary

No production code, test code, configuration, or prior report was edited by
this review. The requested report is the only file written. Security findings
remain owned by the independent security review; parent owns consolidation and
the final QG-2 gate verdict.
