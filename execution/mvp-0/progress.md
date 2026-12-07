# Progress — MVP-0

## Current reconciliation — 2026-12-07

Source snapshot: active PoC branch `72db3831eb2aa79d5314400670d2deaf35b984a0`; main snapshot `5cb2536bb918fe46cdc2b37216e3d7784c039abd`. This reconciliation supersedes the older phase/status summaries below, not their historical approvals or evidence. No new runtime tests were executed in this correction.

| Package | State | Actual delivery / next action |
|---|---|---|
| A0 | COMPLETED (historical integrated foundation) | Existing scaffold on main; do not repeat unless affected mandatory evidence requires it. |
| A1 | COMPLETED (historical integrated runtime substrate) | Django health, PostgreSQL/Kafka/ingress; archived and merged via PR #12. Historical tests not rerun here. |
| A2 | IN_PROGRESS | POC01–03 historical proof reports; POC04 incomplete. Proofs are not runtime feature delivery. Reverify changed source/runner inputs before gate. |
| A3 | PENDING | Production jobs, Outbox/Inbox, worker and Flow composition, dependency locks and migrations. |
| A4 | PENDING | Production create/status/result REST endpoints and contracts. |
| A5 | PENDING | Actual React application, API integration and observable result. |
| A6 | PENDING | Runtime telemetry integration and trace evidence. |
| A7 | PENDING | Integrated regression and acceptance. |
| AFR | PENDING | Framework review after A7; explicit acceptance before 0B. |
| B0–B6 | PENDING | Blocked by AFR/stage acceptance; no 0B implementation. |

### A2 correction

- POC01: historical compatibility proof PASS reported; probe repository/database/broker are test harnesses, not delivered runtime Outbox.
- POC02: historical archived proof; InboxAdapter contains generated test schema/effects/inspection APIs. Keep harness isolated; implement reusable Inbox persistence in A3 using approved Django UoW/migrations and verified atomicity semantics, not by moving test schema creation into production.
- POC03: extracted reusable W3C propagation and diagnostics to `backend/telemetry/propagation.py`; tests import it. Historical archived proof preserved; current POC03 evidence requires rerun (NOT_RUN).
- POC04: extracted real Flow to `backend/diagnostics/flow.py`, removed fallback fake Flow/Pydantic, updated test imports and isolated runner. P04.1 historical dependency compatibility evidence preserved; P04.2 current verification NOT_RUN; P04.3–P04.5 incomplete. No QG-2 PASS. Runtime dependencies/image composition and production worker remain A3, not delivered by extraction.
- Existing POC04 G1/G2 approved test-only paths. User requested production code correction; source placement and runner inputs changed, so the exact revised plan/affected artifact approval must be reconciled before further implementation or archive. Do not silently reuse old hashes.
- Next: integrate latest main framework without overwriting user config/work, reconcile scope and approvals, rerun affected POC03/P04 checks with real dependencies, finish only required POC04 integration, then move immediately to A3 production code. Do not add more speculative tests or validators.

## Historical records (preserved)


## Resume reconciliation — 2026-12-06

- Actual integrated revision: `main` at `HEAD` (resolve with `git rev-parse HEAD` at gate execution).
- A0/P0 foundation and A1 runtime substrate are present, but full 0A is not implemented.
- Historical A1 QG-2 evidence is bound to older revisions and must not be reused as current-revision evidence without reconciliation under the current quality-gate policy.
- `task --list-all` is available; Docker checks require the authorized Docker group path when the shell is not in the active group.
- The approved Agent Framework Review specification exists at `specification/mvp-0/stage-a/AGENT_FRAMEWORK_REVIEW.md`; its acceptance still follows 0A completion.
- Existing untracked execution artifacts are preserved and are not treated as authoritative integrated evidence.

## Next approved planning package

- Change: `mvp-0a-a2-poc01-outbox-compatibility`.
- Scope: POC01 only — Django/PostgreSQL transaction atomicity, approved Outbox compatibility, acknowledgement ordering, crash-after-ack duplicate safety, metadata preservation, and immediate bounded retry without delayed scheduling.
- OpenSpec status: all four planning artifacts complete; strict validation PASS.
- Artifact SHA256:
  - `proposal.md`: `219aa6af74e44b562b7242e4093ec67de292e4e0d6d6329ab73daa7bcbadb93e`
  - `specs/transactional-outbox/spec.md`: `d0014701eb03c74db1d16348ab65be35fb42ddb3d2b2320808bd50eea3de9ad0`
  - `design.md`: `45cd0dba7fcdec53d52849fdb0dcbb74a58e7c9e398d7aafc1b324ebb742cdcf`
  - `tasks.md`: `8fdd6fbc334a99a26c0631f4c089892c37d97306553ad32225ba77b56f349bac`
- G1 specification approval: APPROVED — user text `potwierdzam`, 2026-12-06.
- No implementation is authorized until this exact artifact set is approved, followed by a separate G2 detailed-plan approval.

## A2-P01 G2 plan

- Detailed plan: `execution/mvp-0a-a2-poc01-outbox-compatibility/implementation-plan.md`.
- Task context: `execution/mvp-0a-a2-poc01-outbox-compatibility/tasks/P01/context.md`.
- Superpowers plan: `docs/superpowers/plans/2026-12-06-mvp-0a-a2-poc01-outbox-compatibility.md`.
- SHA256:
  - implementation plan: `6e47007edd2c459fb230cab9adf7b2e74cc8c4bb9fa649ed8c7f61229e5e9857`
  - task context: `be64ee8b0c6eb507c155d87cfaa6a138b3f88f48a5f265a88a1b99f52c0f6384`
  - Superpowers plan: `29290b62313a0f0400dfac2bc63393b628ee25a0d740f986abd074365f97a407`
- G2 detailed-plan approval: PENDING.
- Implementation, dependency installation, and specialist execution are paused until exact G2 approval.

## A2-P01 implementation pause — 2026-12-06

- G2 approval: APPROVED — user text `potwierdzam`, 2026-12-06.
- P01.1 started with Python 3.12.16 and temporary venv `/tmp/poc01-venv`.
- `python-outbox-core==0.1.0`, `psycopg==3.3.9`, and `pytest==9.2.0` installed in the temporary environment.
- Environment test added at `tests/poc01/test_environment.py` and independently rerun.
- Result: **BLOCKED** — PostgreSQL `127.0.0.1:5432` connection refused; Docker daemon access denied at `/var/run/docker.sock`.
- P01.1 harness is complete; its environment and contract tests run against the temporary PostgreSQL container.
- POC01 contract revised by explicit user decision: delayed retry and `available_at` are removed from MVP-0 while retaining `python-outbox-core==0.1.0`.
- P01.2 onward may resume against the revised immediate-retry contract; no replacement queue or scheduler may be added.
- POC01 QG-1/QG-2: **PASS** at exact `HEAD`; 19 PostgreSQL tests pass, independent code/security reviews pass, and production publisher controls remain deferred to A3.

## Next package — POC02

- Change: `mvp-0a-a2-poc02-faststream-inbox`.
- Scope: real FastStream/Kafka consumer, PostgreSQL Inbox deduplication, commit-before-ACK, redelivery/restart/rebalance, stale-generation no-op, bounded immediate retry, and safe invalid-envelope disposition.
- Explicit exclusions: delayed retry, `available_at`, DLQ, Celery, Redis, replacement queues, and production worker implementation.
- OpenSpec strict validation: PASS.
- Artifact SHA256:
  - `proposal.md`: `5a302035a69ae8700b4dc0185ec1e97e81f107f9df76dbe3bbc019961ae30c39`
  - `specs/faststream-inbox-consumer/spec.md`: `a97d53cfe24dcac46e9cf1b350150129ced71c35f1ad995801eb6e7ed75cacea`
  - `design.md`: `3b0c51fe2e17c86b38da322a23d0a2f5333f5f04c9626a460bdc698ef59d4f66`
  - `tasks.md`: `35e6376e287a69913b62a30e1d8502e3475950d8dd341e8a33f5edc2c092d7a6`
- G1 specification approval: APPROVED — user text `potwierdzam`, 2026-12-06.
- No POC02 code or dependencies have been added.

## POC02 G2 plan

- Base revision: `ad207136569e19832cf1789de6f8b83ccdb183e8`.
- Detailed plan: `execution/mvp-0a-a2-poc02-faststream-inbox/implementation-plan.md`.
- Task context: `execution/mvp-0a-a2-poc02-faststream-inbox/tasks/P02/context.md`.
- Plan SHA256: `6761cf72d6992c0729dc1072b74b9d0a39a172e3aad361484db17b950b38fceb`.
- Context SHA256: `bf126d597a5020853ecc41697cc2c289cd3c347c2b5851c7400fa5181af12673`.
- G2 detailed-plan approval: APPROVED — user text `potwierdzam`, 2026-12-06.
- Implementation may proceed under the approved owned-path plan.

## Current state

- Phase: A1 runtime substrate correction and QG-2 re-verification.
- Baseline: `a6465c0` (`mvp-0a-foundation-hardening`).
- A0/P0 foundation: present; full 0A: not implemented.
- 0B: blocked by 0A acceptance and explicit Agent Framework Review acceptance.
- QG-3: not applicable yet.

## Specialist evidence

- `spec_analyst`: completed; requirements and stage gate confirmed.
- `code_analyst`: completed; A0-only implementation and stale evidence identified.
- `software_architect`: completed; PoC-first vertical-slice decomposition returned.
- `enhanced_planner`: completed; dependency DAG and ownership lanes returned.

Reports are preserved in native session history; consolidated findings are in `requirements-analysis.md` and `code-analysis.md`.

## Roadmap

1. Reconcile baseline evidence and obtain merge approval for the exact A0 revision if required.
2. A1 runtime substrate: Compose PostgreSQL/Kafka/Django/readiness/proxy skeleton.
3. POC01/02/03/04a and dependent 0A job/worker/API/UI/Jaeger packages, each with OpenSpec G1/G2, QG-1/QG-2 and independent review.
4. 0A acceptance and Agent Framework Review; stop for explicit user acceptance.
5. 0B completion packages and final QG-3.

## Gate status

- Current package `mvp-0a-a1-runtime`: G1 and detailed G2 plan approved; implementation candidate is under post-review correction.
- QG-2: PASS at evidence revision `9db69e8`; code, architecture, security, and serial E2E reviews all PASS. A1 archived as `2026-12-06-mvp-0a-a1-runtime`; merge remains pending explicit approval.
- No merge, archive, deployment, or MVP completion claim is authorized.

## G1 package awaiting approval

- Change: `mvp-0a-a1-runtime`
- Scope: runtime substrate only; PostgreSQL, Kafka, Django bootstrap/readiness, ingress skeleton, persistence/isolation checks.
- Strict OpenSpec validation: PASS (`openspec validate mvp-0a-a1-runtime --type change --strict --no-interactive`).
- Artifact SHA256:
  - `proposal.md`: `26d0d6be707bcbb7a72d57ae3e25635733dd20c99d78940158eb890aa55a0624`
  - `specs/runtime-substrate/spec.md`: `568bed5411f5fec06bed4dd016bc6239b2645a0a5176898a62ec691eb73893ff`
  - `design.md`: `caf6fb51515b64a17646db27e3dc92af842a9801b7b879b2b5ffebe13d4d7edc`
  - `tasks.md`: `00d6660f0598d29f81afb3aad519d678ea8d24110f713612145cac05ec825c95`
- Approval: APPROVED — user text `approve`, 2026-12-05.

## G2 plan approval

- Plan: `execution/mvp-0a-a1-runtime/implementation-plan.md`
- Superseded plan SHA256: `c660258d6dcb452f0ab9e05d89592aa469fc06de333e396cd3119bb823d7c4b7`
- Current plan SHA256: `e7ea1cd4ad930db21342b037eb6f8b454e895cde36da2657d6544552d89425d9`
- Task context hashes:
  - T1 `8aec3945538e779b598538e62562c20fd562367ee1bd49c0b4a17de0253baad1`
  - T2 `887bad6155f533123b7d971db15cc5650ef07db27789ca3fac396e5013c00cdf`
  - T3 `73c62caee5900d5eb50a30f615f2b0ca1ba5964c1ae9125fa710c5f41e599e03`
  - T4 `6da7b36497122df98c372377862e575ad433236d7417764e2b9dd833d59b8839`
- Strict OpenSpec validation: PASS.
- Native G2 advisor launches: unavailable because the agent thread limit was reached; existing completed architect/planner analyses were reused and the limitation is recorded here.
- Approval: APPROVED — user text `approve g2`, 2026-12-05.

## T1/T2 QG-1

- T1: PASS. Agent report `execution/mvp-0a-a1-runtime/results/T1.md`; parent rerun in Python 3.12 container: Ruff clean, `4 passed`.
- T2: PASS after correction. Agent report `execution/mvp-0a-a1-runtime/results/T2.md`; parent rerun: hash-enforced build/base/dev install PASS, `pip check` PASS, strict pip-audit PASS with no known vulnerabilities; backend image build/non-root/foundation contract PASS.
- Ownership verification: current T1/T2 implementation paths are disjoint and no Compose/runtime integration was started.
- T3: PASS after correction. Runtime Compose, PostgreSQL, Kafka, backend, ingress, persistence, isolation, and A0 validator compatibility verified; reports `T3.md` and `T3-correction.md`.
- T4: PASS after correction. Parent rerun `timeout 600s bash tests/runtime/test_runtime.sh` → all six A1 BDD scenarios passed; report `T4.md`.
- Next action: exact candidate revision, independent reviews, and QG-2.
