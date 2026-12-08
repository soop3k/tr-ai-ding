# MVP-0A independent code review — r5 targeted re-review

Revision reviewed: current uncommitted workspace on 2026-12-07. There is no
immutable revision. Review is read-only except for this report and covers the
latest Worker/Outbox health-component patch, `.env` mode correction, prior r4
findings, affected runtime callers, and refreshed configured checks.

## Verdict

**BLOCKED.** The latest health patch closes the missing six-card component
surface without claiming worker or outbox readiness: both components are
explicitly `UNKNOWN` with bounded explanatory details. The `.env` mode is
`DJANGO_DEBUG=false`. However, mandatory integrated acceptance evidence is
still unavailable or failing in the configured runners.

## Prior finding dispositions

### MVP0A-CR-008 — RESOLVED

- Requirement: `specification/mvp-0/ui/UI-00-system-diagnostics/SPEC.md` and
  `specification/mvp-0/REST_API.md` require the six health components REST API,
  PostgreSQL, Kafka, Worker, Outbox, and Telemetry, with status and checked
  time; valid states include `UNKNOWN` and the contract requires no false
  greens.
- Current evidence: `backend/config/health.py` now emits `worker` and `outbox`
  entries with `status: UNKNOWN`, the shared `checked_at`, and explicit
  `worker_probe_unavailable` / `outbox_probe_unavailable` details. The health
  unit assertion covers both entries. This is a truthful bounded state and
  does not present unavailable worker/outbox readiness as UP.
- The separate worker/publisher readiness requirement remains consistent with
  the API specification; this patch does not incorrectly make readiness depend
  on Kafka.

### MVP0A-CR-009 — RESOLVED (retained from r4)

The bounded database probe and restoration behavior remain present and are
covered by the passing backend unit suite.

### MVP0A-CR-010 — RESOLVED (retained from r4)

The frontend retains the same idempotency key across a network failure and the
frontend unit suite still passes.

## Remaining blocker

### MVP0A-CR-003 — Mandatory integrated acceptance evidence remains unavailable

- Severity: **BLOCKER**; disposition: **BLOCKER**; owner: parent/integration;
  deadline: before QG-2/current MVP-0A release.
- Requirement: OpenSpec task 5.1, stage-A acceptance criteria, and
  `specification/mvp-0/TESTING.md` require applicable integration, contract,
  coverage, lint/type, security, Docker, BDD, and E2E evidence. A deterministic
  runner failure or zero selected tests is not passing evidence.
- Current exact evidence:
  - `task backend:integration`: 6 collected, 6 deselected, 0 selected;
    exits 5.
  - `task backend:contracts`: 6 collected, 6 deselected, 0 selected; exits 5.
  - `task backend:coverage`: pytest rejects `--cov` and `--cov-report`; exits
    4. `backend/requirements/dev.in` declares `pytest-cov`, but the installed
    `backend/requirements/dev.txt` does not provide it to
    `backend/Dockerfile.check`.
- Passing refreshed checks: `task backend:unit` (29 passed), `task
  frontend:unit` (12 passed), `task backend:bdd` (6 passed), `docker compose
  config -q`, and `git diff --check`.
- Impact: focused tests and BDD do not establish the required real database /
  Kafka boundary, backend contract, or coverage threshold for the integrated
  vertical slice. The configured mandatory gate therefore cannot pass.
- Minimal fix: add or correctly mark the approved integration and contract
  tests, regenerate/verify the native development lock so the check image
  installs `pytest-cov` (and any other declared mandatory tools), then rerun
  all applicable mandatory checks at the integrated revision and record the
  results. Do not treat zero-selected tests or the failed coverage runner as
  success.

## Review boundary

No production code, tests, configuration, or prior report was changed by this
review. The requested report is the only file written. Security findings remain
owned by the independent security review; parent owns consolidation and the
final QG-2 gate verdict.
