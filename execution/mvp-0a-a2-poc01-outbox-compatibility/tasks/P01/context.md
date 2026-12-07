# Task Context — P01

Change: `mvp-0a-a2-poc01-outbox-compatibility`.
Role: named implementation specialist after G2 approval.
Objective: prove approved `python-outbox-core` compatibility with Django/PostgreSQL transaction atomicity and broker publication semantics.
Base revision: current integrated `main` revision at time of G2 approval; parent records the exact SHA before implementation.

Approved sources:

- `openspec/changes/mvp-0a-a2-poc01-outbox-compatibility/proposal.md`
- `openspec/changes/mvp-0a-a2-poc01-outbox-compatibility/design.md`
- `openspec/changes/mvp-0a-a2-poc01-outbox-compatibility/specs/transactional-outbox/spec.md`
- `specification/mvp-0/POC.md`, `DATABASE.md`, and `KAFKA_EVENTS.md`

Allowed writes: `tests/poc01/**` and the package's execution result/context files only. Do not edit production backend modules, Compose topology, shared message schema, OpenAPI, or unrelated execution records.

Acceptance: commit/rollback atomicity, acknowledgement ordering, crash-after-ack duplicate safety, key/header preservation, immediate retry of unpublished records without `available_at`, exact commands and evidence.

Stop and report BLOCKED/FAIL on unavailable Docker/database/runner, unsupported library behavior, dependency-source uncertainty, or any need to replace the approved outbox architecture.
