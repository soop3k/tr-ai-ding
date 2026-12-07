# POC02 implementation plan — FastStream Inbox proof

## Planning metadata

- Change: `mvp-0a-a2-poc02-faststream-inbox`
- Base revision: `ad207136569e19832cf1789de6f8b83ccdb183e8`
- Approved G1 artifacts: proposal/spec/design/tasks from commit `e1c847a4bdbb479b955780847a8f76fb70826b57`
- Implementation scope: `tests/poc02/**`, this execution directory, and no production or shared infrastructure paths.
- Required runtime: Python 3.12, real Kafka and PostgreSQL from an isolated Compose project.

## Ownership and lanes

| Lane | Owner | Exclusive writes | Dependencies |
|---|---|---|---|
| P02 implementation | `backend_developer` | `tests/poc02/**` | this plan, task context, A1 runtime, POC01 envelope contract |
| P02 test review | `test_generator` | advisory/result notes only; no code | implementation scenarios below |
| Parent integration/evidence | parent | `execution/mvp-0a-a2-poc02-faststream-inbox/**`, OpenSpec task checkbox, Git | worker result and QG-1 |
| Final review | `code_reviewer`, `security_auditor`, `e2e_tester` | read-only | exact integrated revision |

No parallel writer may edit `tests/poc02/**`, Compose, backend production modules,
dependency locks, or canonical contracts.

## Task DAG

1. **Harness/API inspection** — create `tests/poc02` harness, pinned direct
   dependency/provenance record, Kafka topic/group isolation, PostgreSQL schema
   isolation, and FastStream API contract probes. Verify prerequisite failure is
   safe and credentials are redacted.
2. **Inbox transaction adapter** — add project-owned test adapter with
   `UNIQUE(message_id, consumer_name)`, immutable terminal outcomes, effect
   table, sanitized disposition, and transaction helpers. Unit/integration tests
   cover first delivery, duplicate, rollback, and invalid input.
3. **Consumer boundary** — exercise real FastStream/Kafka delivery with three
   partitions, an async suspension probe, and a post-commit ACK recorder. Verify
   no broker await occurs inside `transaction.atomic` and no ACK follows a
   rollback.
4. **Recovery semantics** — add deterministic restart/redelivery and rebalance
   probes, stale generation/terminal job no-op, bounded timeout/transient retry,
   and manual recovery disposition. Verify exactly one durable effect.
5. **Evidence and QG-1** — run focused and full POC02 tests, compile/lint/type
   checks applicable to the harness, strict OpenSpec validation, dependency
   provenance, and write task result report with exact revision/output.

## Required BDD/integration scenarios

- three Kafka partitions can be consumed without blocking the event loop;
- first valid delivery commits one Inbox row and one effect;
- duplicate `(message_id, consumer_name)` creates no second effect;
- failure before commit leaves no effect and no ACK;
- successful commit is observable before ACK;
- crash before commit permits restart redelivery and one effect;
- rebalance/offset gap does not lose a message or duplicate an effect;
- stale generation/terminal job is a durable no-op;
- bounded timeout/transient retry remains immediately selectable without
  `available_at`, delayed retry, DLQ, or replacement queue;
- invalid JSON/envelope creates only sanitized durable disposition and no effect;
- trace/correlation headers are preserved for later POC03 integration without
  implementing telemetry in this change.

## Verification commands

The worker must run, with an isolated Compose project and real services:

```bash
POC02_DATABASE_URL=... POC02_KAFKA_BOOTSTRAP_SERVERS=... \
  python -m pytest tests/poc02 -vv
python -m compileall -q tests/poc02
ruff check tests/poc02
openspec validate mvp-0a-a2-poc02-faststream-inbox --type change --strict --no-interactive
git diff --check
```

Docker-backed verification is mandatory. If Docker, Kafka, PostgreSQL, or a
required runner is unavailable, the affected gate is BLOCKED and no dependent
production package may start.

## Stop conditions

- Do not add a production worker, Job Registry, REST/UI, CrewAI Flow, OTel
  exporter, DLQ, Celery, Redis, delayed scheduler, `available_at`, or replacement
  queue.
- Stop and request a spec update if FastStream cannot provide the required
  commit/ACK seam without changing the approved architecture.
- Stop if real Kafka/PostgreSQL evidence cannot run; do not replace it with a
  fake-only PASS.
- Stop if untrusted message identifiers can create or mutate application state.

## QG-1/QG-2 evidence

QG-1 requires owned-path diff, all applicable tests/checks, exact dependency
provenance, result report, and strict OpenSpec validation. QG-2 additionally
requires integrated exact-revision testing, independent code/security/E2E review,
and no mandatory NOT_RUN. Archive only after QG-2 PASS.
