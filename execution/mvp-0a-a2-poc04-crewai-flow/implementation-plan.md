# POC04 implementation plan

## Baseline and approved scope

- Base revision: `323dd6a09fc359c407770afab62fe3a76c08c5f8`
- Change: `mvp-0a-a2-poc04-crewai-flow`
- Revised owned paths: `backend/diagnostics/**`, `backend/telemetry/**`,
  affected `tests/poc03/**` runner/imports and `tests/poc04/**`.
- Approval reconciliation: pending for revised source placement and verification inputs;
  preserve original approved revision and evidence.
- Evidence paths: `execution/mvp-0a-a2-poc04-crewai-flow/**`
- Forbidden writes: unrelated backend packages, `compose.yml`, dependency locks
  outside `tests/poc04`, `frontend/**`, POC01–02 tests, unrelated POC03 changes,
  and all user untracked files.

0A proves one isolated Python-only CrewAI Flow step. It does not implement the
0B retry/recovery policy, lease/fencing, stale-attempt suppression, full step
history, REST/UI, or production worker. Controlled failure and timeout are
harness outcomes with sanitized terminal evidence; no automatic retry is added.

## DAG and ownership

| ID | Owner | Paths | Depends on | Verification |
|---|---|---|---|---|
| P04.1 | python expert | `tests/poc04/requirements.txt`, `Dockerfile`, `run.py`, API contract tests | G2 | pinned install, `pip check`, compile, Ruff, CrewAI Flow API probe |
| P04.2 | python expert | `backend/diagnostics/flow.py`, `tests/poc04/poc04_harness.py` | P04.1 | unit/contract tests for checksum, no LLM, timeout, failure, sanitization |
| P04.3 | backend developer | `tests/poc04/test_integration.py` | P04.2, POC02/03 seams | real Kafka/PostgreSQL/FastStream, UoW before ACK, trace/step evidence |
| P04.4 | test generator/QA specialist | `tests/poc04/test_responsiveness.py` | P04.2 | concurrent delivery and event-loop watchdog evidence |
| P04.5 | parent | execution reports and task checkboxes | P04.1–P04.4 | exact runner, strict OpenSpec, diff/ownership check |

No parallel writer may modify shared dependency locks or overlapping POC04
paths. P04.1 and P04.2 are sequential because the pinned CrewAI API must be
characterized before the Flow adapter is designed. P04.3 and P04.4 may be
parallel only if they use disjoint test files and share no mutable services;
the heavy Docker runner is serialized.

Before completing P04.2, re-run POC03 against the extracted tracing module and POC04 against real CrewAI in the existing isolated runner; do not rely on historical results. Preserve POC01/02 harness evidence; A3 implements the real Django persistence/worker rather than copying test-specific schemas.

## Required BDD/integration scenarios

1. Valid command returns SHA-256 of UTF-8 `traiding-mvp0` without newline:
   `924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5`.
2. Flow constructs and runs with no provider credentials, LLM client, or
   network call.
3. Successful result and step evidence are visible through an independent DB
   connection before manual ACK; committed offset follows the commit.
4. Simulated failure produces fixed sanitized error evidence and no success
   effect.
5. Timeout is bounded by configured timeout plus margin and creates no success
   effect.
6. W3C trace/correlation identity reaches the Flow-step and DB evidence and
   is queryable in Jaeger where the harness includes Jaeger.
7. A delayed delivery does not starve a concurrent delivery or event-loop
   watchdog; both have independent committed results and ACKs.

## Gate and correction policy

- Each task writes a result report and passes task-level QG-1 before integration.
- Parent verifies actual diffs and runner output; agents do not commit.
- Final QG-2 requires Docker-backed tests, strict OpenSpec validation,
  independent code review, independent security review, and independent
  integration/E2E review at the exact integrated revision.
- Maximum five correction rounds; unresolved mandatory failures stop the change
  as FAIL/BLOCKED and do not permit archive or dependent worker work.
