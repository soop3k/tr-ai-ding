# POC04 task context

## Objective

Implement the approved test-only POC04 proof described in the OpenSpec change
and `implementation-plan.md`: one real Python-only CrewAI Flow step through the
FastStream/PostgreSQL boundary, with deterministic checksum, sanitized failure
and timeout outcomes, trace/step evidence, commit-before-ACK, and concurrency
responsiveness.

## Constraints

- Base revision: `323dd6a09fc359c407770afab62fe3a76c08c5f8`
- Write only `tests/poc04/**` for implementation; no commits by specialists.
- No LLM/provider credentials, network call, delayed retry, DLQ, Redis,
  replacement queue, production worker, Compose, REST, UI, or backend lock.
- Do not hold DB transactions across Flow execution, network awaits, or ACK.
- Reuse POC02 FastStream manual-ACK and POC03 trace/redaction patterns without
  modifying those directories.

## Acceptance

- Exact SHA-256 checksum and no-LLM proof pass.
- Real Kafka/PostgreSQL/FastStream integration persists result/evidence before
  ACK and verifies committed offset.
- Controlled failure and timeout are bounded, sanitized, and cannot create a
  false success.
- Concurrent deliveries keep watchdog ticks progressing.
- Docker runner has immutable image/dependency provenance, `pip check`, compile,
  Ruff, strict OpenSpec validation, cleanup, and non-root hardened check image.
