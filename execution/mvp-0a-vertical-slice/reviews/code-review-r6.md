# Independent code review R6 — 2026-12-07

## Verdict

**BLOCKED** for MVP-0A QG-2.

## Findings

- **CR-001 — BLOCKER / HIGH:** `backend/tests/integration/test_mvp0a_boundaries.py` uses Django's default SQLite database and an in-process `Delivery` object. `compose.yml` gives `backend-check` no Docker socket or Testcontainers fixture. The passing four tests therefore do not prove PostgreSQL/Kafka transaction, delivery, redelivery, or ack-after-commit behavior required by `specification/mvp-0/TESTING.md` T03–T07 and A-AC03/A-AC07.
- **CR-002 — RESOLVED:** E2E was changed to `tasks/run-e2e.sh`, which uses a unique Compose project, isolated volumes/network, collision-resistant ingress port, and targeted cleanup. The isolated Playwright rerun passed 1/1.
- **CR-003 — RESOLVED:** `backend/jobs/worker.py` now gives the 60-second Flow timeout a 30-second lease margin (`LEASE_SECONDS=90`). Post-fix unit and coverage runs passed.
- **CR-004 — BLOCKER / HIGH:** native dependency audits are unavailable because `pypi.org` and `registry.npmjs.org` fail DNS resolution; see security review R6.

## Passing evidence

Current reruns: unit 32, integration 4 (SQLite/in-process limitation above), contracts 5, architecture 3, BDD 6, combined coverage 50 with 84.69%, strict runtime mypy PASS, Ruff/format PASS, Compose config PASS, OpenSpec validation PASS, frontend unit/type/lint/format/build PASS, isolated real Compose E2E 1/1 PASS.

No files were changed by the review agent.
