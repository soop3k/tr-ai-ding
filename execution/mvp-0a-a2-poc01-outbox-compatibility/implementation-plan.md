# Implementation Plan — mvp-0a-a2-poc01-outbox-compatibility

Approved G1 OpenSpec change: `openspec/changes/mvp-0a-a2-poc01-outbox-compatibility/`; user approval `potwierdzam`, 2026-12-06.

## Scope and architecture

POC01 validates the approved `python-outbox-core` approach with Django/PostgreSQL transaction boundaries. It is an isolated PoC only: no production Job Registry, REST, FastStream consumer, CrewAI Flow, UI, full telemetry, custom queue, retry topic, or DLQ.

The test-only adapter exposes the minimum seam needed by later application code: enqueue domain state plus Outbox state atomically, publish outside the database transaction, mark published only after broker acknowledgement, and reselect unpublished records on a later bounded sweep. Library-specific storage and APIs remain inside the adapter; delayed retry scheduling is excluded from MVP-0.

## Dependency DAG and ownership

| ID | Owner | Dependencies | Exclusive paths | Acceptance |
|---|---|---|---|---|
| P01.1 | python_expert | none | `tests/poc01/**` harness and contract tests | library API/version/storage/ack/immediate-retry compatibility |
| P01.2 | backend_developer | P01.1 | `tests/poc01/**` transaction/publication probes | atomic commit/rollback and ack ordering |
| P01.3 | test_generator + parent | P01.2 | `tests/poc01/test_outbox_retry.py`, `execution/mvp-0a-a2-poc01-outbox-compatibility/**` | immediate retry, evidence, QG aggregation |

Tasks are serialized because they share the test adapter and contract evidence. Parent owns Git, OpenSpec lifecycle, execution records, approvals, integration, and final gate verdicts. No task may modify `compose.yml`, production backend modules, shared contracts, or dependency locks without explicit scope expansion.

## BDD/PoC scenarios defined before implementation

- Commit persists domain state and exactly one Outbox record.
- Transaction failure rolls back both records.
- Broker rejection/no ack retains an unpublished, retryable record.
- Successful ack precedes `published_at` persistence.
- Crash after ack permits duplicate delivery but preserves stable identity, key, payload, and headers.
- An unpublished record is selectable on a later bounded sweep without requiring `available_at`.

## Stop conditions

- Missing Docker/Task runner/database capability is BLOCKED; do not claim partial PASS.
- Missing library storage, acknowledgement, or immediate-retry semantics is a POC FAIL; delayed retry is not a blocker and no replacement scheduler may be added.
- Any transaction spanning network I/O, metadata loss, non-idempotent restart behavior, or unverified dependency source blocks QG-2.

## Required verification

- `pytest tests/poc01 -vv` in an isolated Python 3.12/PostgreSQL environment.
- Existing foundation checks remain green.
- `openspec validate mvp-0a-a2-poc01-outbox-compatibility --type change --strict --no-interactive`.
- `git diff --check`.
- Independent code/security review of the exact integrated revision.

## Gate status

- G1 specification approval: APPROVED — user text `potwierdzam`, 2026-12-06.
- G2 detailed plan approval: APPROVED — user text `potwierdzam`, 2026-12-06.
- QG-1: PASS — 19-test PostgreSQL POC01 suite, strict OpenSpec validation, compile check, and diff check recorded in the result report.
- QG-2: PASS — independent code review and security review PASS at exact `HEAD`, with evidence bound by `git rev-parse HEAD`; REL-001 is explicitly deferred to A3.
- QG-3: NOT_APPLICABLE to this PoC package.
