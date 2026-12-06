# Task context — P02 FastStream Inbox proof

## Assignment

Implement the approved POC02 test-only compatibility proof for FastStream,
Kafka, Django, PostgreSQL, and Inbox processing. Do not implement production
jobs, worker, REST, UI, Flow, or telemetry.

## Base and ownership

- Base revision: `ad207136569e19832cf1789de6f8b83ccdb183e8`
- Allowed writes: `tests/poc02/**` only.
- Do not edit: `compose.yml`, `backend/**`, `frontend/**`, dependency locks,
  `specification/**`, `openspec/**`, other tests, user-owned untracked files,
  or execution records.
- Do not commit; parent owns Git integration.

## Acceptance criteria

- Real FastStream/Kafka and PostgreSQL path is exercised; fake-only tests are
  insufficient for acceptance.
- Inbox uniqueness is `(message_id, consumer_name)` and terminal outcomes are
  immutable.
- Valid first delivery has one committed durable effect; duplicate delivery has
  no second effect.
- ACK is emitted only after commit; rollback/crash-before-commit leaves delivery
  eligible for redelivery and leaves no effect.
- Restart/rebalance and stale-generation scenarios are covered.
- Timeout/transient retry is bounded and immediate only; no `available_at`,
  delayed scheduler, DLQ, Celery, Redis, or replacement queue.
- Invalid messages are safely disposed with sanitized diagnostics and no effect.
- Secrets are redacted; per-run Kafka topics/groups and PostgreSQL schemas are
  isolated and cleaned up.

## Required tests/evidence

Add named tests for every scenario in the approved spec and plan. Run the full
POC02 suite against a real isolated stack, compile checks, applicable Ruff
checks, and report exact versions and dependency hashes. Do not claim PASS when
Docker/Kafka/PostgreSQL is unavailable.

## Reporting

Return changed files, test commands and exact outputs, environment/image
identifiers, known limitations, and any blocker. No recursive delegation.
