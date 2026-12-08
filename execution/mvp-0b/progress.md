# Progress — MVP-0B

## B0 — 0A and Agent Framework Review boundary

- State: PASS (reconciliation complete; no B1 implementation started).
- Source plan: `specification/mvp-0/stage-b/IMPLEMENTATION_PLAN.md`.
- 0A acceptance evidence: `execution/mvp-0/progress.md` records final 0A
  security/code-review results, Testcontainers integration, coverage, frontend
  checks, isolated E2E, OpenSpec completion, archive, and spec synchronization.
- 0A OpenSpec archive: `openspec/changes/archive/2026-12-07-mvp-0a-vertical-slice/`.
- AFR report: `execution/mvp-0/stage-a/agent-framework-review.md`.
- AFR report SHA256: `d6192bd59b2e01510a7e2c8f9537a41c0a4157792630204ccdef2d0fefbeb667`.
- User acceptance: recorded in the append-only MVP-0 progress entry dated
  2026-12-07; the accepted scope includes the documented npm/DNS limitation.
- Verification: `openspec validate mvp-0a-a2-poc04-crewai-flow --type change
  --strict --no-interactive` returned valid for the remaining active change.
- Repository readiness: branch `mvp-0a-vertical-slice`; current worktree has
  known uncommitted 0A/POC artifacts and POC04 edits. No cleanup, reset, stash,
  branch switch, or overwrite was performed.

## B1 — remaining PoC01–04 completion

- State: BLOCKED pending workspace-ownership decision, exact B1 change/plan,
  and combined G1/G2 approval.
- Dependency: B0 PASS.
- Independent inventory: `execution/mvp-0b/b1-readiness.md`.
- Findings: POC01 and POC02 lack current crash/restart, partition/rebalance,
  and recovery evidence; POC03 lacks current Loki, persistent-retention, and
  telemetry-failure-isolation evidence; POC04 lacks a current runnable harness
  and all 0B recovery/retry/lease/fencing/history evidence.
- Ownership blocker: the dirty tree has modified `backend/diagnostics/flow.py`
  and deleted `tests/poc04/Dockerfile` plus `tests/poc04/run.py`, alongside
  broad untracked application artifacts. These paths must not be restored or
  overwritten without confirming they are intended B1 work. User confirmed on
  2026-12-07 that the deletions are intentional.
- B1 planning artifacts: `openspec/changes/mvp-0b-b1-poc-completion/`.
- Strict validation: `openspec validate mvp-0b-b1-poc-completion --type change
  --strict --no-interactive` returned valid.
- Artifact SHA256: proposal
  `0f8ceef1723296e2cc7845781bcced6c9ac3f71685e89728bdba28d413716d82`, spec
  `31450dcbddfc2f9955a4961ba406d6084d1d54118035b412178210e828385ff6`, design
  `2fad3f5f88b47b9adc8c0b816e4e249597bdbba8c1041f3fa15da6c28ecc4690`, tasks
  `5dfedd642cfcbbd5d342af1df0d7d1041c126610c3da1e74f07f98ff5fdcf24d`.
- Next action: obtain explicit combined G1/G2 approval for these exact B1
  artifacts, then apply the approved tasks.

## B1 approval and execution — 2026-12-07

- User approved combined G1/G2 for the exact B1 artifacts on 2026-12-07.
- Task 1.1 is PASS at task level; evidence is
  `execution/mvp-0b/task-1.1-result.md` and the independent inventory.
- Task 1.2 is the active implementation task. Intentional POC04 harness
  deletions remain preserved.
- Task 1.2 is now PASS at task level. Evidence is
  `execution/mvp-0b/task-1.2-result.md`; independent review returned SPEC
  COMPLIANCE PASS and TASK QUALITY PASS. The next dependency-ready work is
  POC01 crash/restart publication proof.
- Task 2.1 evidence is technically complete for the existing publisher, but
  remains BLOCKED for task acceptance by independent review finding B1-2.1-02:
  the authoritative POC matrix names `python-outbox-core`, absent from the
  runtime and lockfiles. The replay-test quality gap was corrected and
  re-reviewed; the library mismatch is carried as REQUIRED_BEFORE_RELEASE and
  must be explicitly reconciled before B1 QG-2 or dependent acceptance.
- User decision on 2026-12-08: explicitly approve the existing custom
  `DjangoOutboxStore`/`OutboxPublisherAdapter` as the accepted POC01 mechanism,
  instead of integrating `python-outbox-core`. Task 2.1 is accepted for the
  verified custom implementation; the deviation from the original POC matrix
  is recorded and is not a hidden waiver.
- Task 2.2 is PASS at task level after two correction rounds. The supported
  lease-reaper service and three-way partition barrier are verified in
  `execution/mvp-0b/task-2.2-result.md`; independent review returned SPEC
  COMPLIANCE PASS and TASK QUALITY PASS. The low informational report-image
  fingerprint note is non-blocking.

## B2–B6

- State: PENDING; dependency-gated by B1 and subsequent stage gates.
### B1 task 3.1 security re-review — BLOCKED (2026-12-07)

- SEC-03 subscriber exception-chain leak is closed and independently verified.
- SEC-04 deployed Promtail configuration is now scoped by Compose project and
  application-service allowlist; PostgreSQL and unrelated infrastructure are
  excluded. Compose, syntax, and YAML allowlist regression checks pass.
- Independent security re-review still reports SEC-04-R1 BLOCKER because the
  runtime regression has not produced accepted Loki evidence. The Docker
  daemon timestamps test containers several days behind the host; Promtail's
  Docker-SD probe therefore hits old-sample rejection before the approved
  marker reaches Loki, even with the isolated project and test Loki overrides.
- Task 3.1 remains unchecked. Do not record QG-1/QG-2 PASS until a runtime
  marker test proves approved-project/application logs arrive and wrong-project
  plus PostgreSQL markers do not.
- User decision on 2026-12-08: approve the current POC03 evidence with the
  Promtail runtime-boundary limitation accepted explicitly. Task 3.1 is now
  accepted with that limitation recorded; this is not evidence that the
  unresolved Docker-clock/Loki marker regression passed.

### B1 task 3.2 — PASS (2026-12-07)

- Production Flow worker now persists sanitized terminal outcomes on durable
  `JobStep` records while preserving claim/finalize generation and lease
  fencing. Focused jobs coverage passes: 26 tests.
- Independent review confirmed durable history, retry/lease fencing,
  duplicate-finalization prevention, and stale-attempt rejection.
- The review initially found the user-confirmed POC04 harness files staged as
  additions. The parent reconciled the index with the intentional deletion;
  `tests/poc04/Dockerfile` and `tests/poc04/run.py` are absent.
- Parent verification: Ruff lint, format, mypy (35 source files), Compose
  config, focused jobs tests, and diff checks pass. Task 3.2 is checked.
- Targeted re-review after index reconciliation: PASS; both deleted harness
  paths are absent from the working tree and index, fingerprints match, and
  the refreshed jobs suite passes 26 tests.

## Resume evidence — 2026-12-08 (simplified observability acceptance)

- The extended POC03 Testcontainers scenarios were stopped at the user's
  explicit direction. No Loki max-age override, stale-log investigation, or
  infrastructure rebuild was retained.
- The current acceptance is the single real-job smoke plus T14/T23 checks from
  `specification/mvp-0/TESTING.md`, `OBSERVABILITY.md`, and `DECISIONS.md`.
- Reused valid real-stack diagnostic evidence for job
  `3148e292-fc7e-4abf-980b-6594a48dc4fb`, checksum
  `924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5`, and
  trace `ebe2e4e88210925fb707998055c84b1a`. Jaeger returned the trace with
  HTTP 202 REST and diagnostic Flow spans. The current running stack returned
  health with API/database/Kafka/telemetry UP and worker/outbox UNKNOWN.
- Simplified POC03 acceptance is BLOCKED at the current running-stack
  checkpoint: Loki, Prometheus, Grafana, Kafbat, and Promtail services are not
  running, so fresh correlated log/metric/tool-availability reads cannot be
  obtained. The backend image also predates the current CSRF route, so a new
  REST job cannot be created without rebuilding/recreating infrastructure,
  which the user explicitly prohibited. No production seven-day retention
  configuration was changed.
- POC02 correction: `test_finalize_rollback_keeps_later_offset_behind_unresolved_record`
  was failing because its monkeypatched `fail_first` helper did not accept the
  production `step_result=` keyword and therefore never reached the injected
  rollback checkpoint. After the minimal test-helper correction, the focused
  case passed and the full POC02 recovery file passed 5 tests, including the
  three-partition, restart, timeout/retry, rollback, and rebalance scenarios.
- The full prior `task test:all` run remains recorded as failed on the old
  extended POC03 allowlist scenario and the now-corrected POC02 helper. It was
  intentionally not rerun after the user stopped that obsolete POC03 scope.
- Required independent code/security/integration review dispatch could not be
  launched because the configured specialist roles were unavailable in this
  session. QG-2 therefore remains BLOCKED; no archive, merge, deployment, or
  QG-2 PASS is claimed.

## Simplified POC03 completion — 2026-12-08

- The obsolete extended POC03 Testcontainers scenarios remain stopped. No
  stale-log troubleshooting, Loki max-age override, or additional fixture was
  run.
- The actual Compose stack was brought to the current application revision;
  the existing Jaeger volume was retained and its process ownership corrected
  so the configured persistent Badger store could start. Only the stale
  ingress/Jaeger boundary and rebuilt application image were recreated; no
  persistent volume was removed.
- One fresh real diagnostic job was submitted through the public REST route:
  job `02a0f833-2436-4ffe-a6f1-04394a6a7e7f`, status `COMPLETED`, attempt count
  `1`, checksum `924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5`,
  trace `78c1a2afe32feb08baed48e6a1e6e154`.
- Fresh Jaeger data contains the REST, outbox, database, Kafka consume, and
  worker spans for that trace. Fresh Loki data contains the worker's
  correlated `worker.process` and `kafka.consume` JSON records. Prometheus
  reports a healthy current scrape; Grafana `/api/health` and Kafbat
  `/actuator/health` both report healthy.
- Retention remains production-safe and unchanged: Prometheus
  `--storage.tsdb.retention.time=7d`, Loki `retention_period: 1w`, and Jaeger
  `BADGER_SPAN_STORE_TTL=168h` with non-ephemeral Badger storage.
- POC03 simplified acceptance is PASS. B1 QG-2 remains BLOCKED only for the
  actual missing independent code/security/integration review capability;
  this does not block the working application or justify claiming a full B1
  gate.

## Framework 2.0 continuation — B2 scope prepared 2026-12-08

- The pending independent B1 code/security/integration review is recorded as
  an acceptance/review limitation only; it does not block independent B2
  implementation readiness under the current dependency plan.
- The next dependency-ready functional package is
  `mvp-0b-b2-job-lifecycle`. Its exact G1/G2 artifacts are complete and
  strictly validated (`openspec validate ... --strict --no-interactive` PASS).
- B2 scope is limited to durable job/attempt/step history, bounded retry and
  interruption recovery, generation/lease fencing, manual retry idempotency,
  and safe terminal-job maintenance. It explicitly reuses the working
  runtime and does not reopen POC03 or observability infrastructure.
- Artifact SHA256: proposal
  `a9498d0ab4d98656719e24cff04fd078446662d56f4cabe2e32c8540b9bb0630`,
  diagnostic-job delta
  `ee936984f3f4a9602f46e245cdfeff3b7a70fdaa05098bf0d42d761e59954ef3`,
  job-maintenance delta
  `c4fed9ea5fe8b4eb9f894decc431a90b46bac9ef1d4387ee287dc8573c52c3f2`,
  design
  `11aa16b569c0447b88b9c580bf293397fcc85fbd2f20e838c20984f8732710bf`,
  tasks
  `c33d5e6e94a69d6d69b31ed0790bbdbce32a9bcbf2de59f70e51a0bed0bd65b5`.
- State: AWAITING_USER for explicit combined G1/G2 approval of this exact B2
  package. No B2 code was changed while preparing the approval artifacts.

## B2 implementation complete — 2026-12-08

- Applied approved change `mvp-0b-b2-job-lifecycle`; all 12 tracked tasks are
  complete and strict OpenSpec validation passes.
- Delivered durable Flow-step history in execution responses and generated
  contracts, stable retry idempotency replay responses, the required JobStep
  migration, and maintenance scheduling for lease recovery plus bounded
  terminal cleanup.
- Corrected review findings before completion: interrupted jobs remain
  recoverable, cleanup rechecks locked terminal eligibility to prevent retry
  races, and expired attempts persist duration.
- Independent code and security reviews both pass after targeted re-review.
- Verification evidence is in `execution/mvp-0b-b2-job-lifecycle/result.md`.
- Working stack remains healthy; POC03 evidence and seven-day telemetry
  retention were preserved and not reverified.
- State: AWAITING_USER for B2 package acceptance before dependent B3 contract
  expansion. Pending B1 independent review remains separately recorded and is
  not a blocker for this implementation result.

## B2 acceptance and B3 scope — 2026-12-08

- User approved B2 package acceptance. B2 is accepted for continuation; the
  unrelated pending B1 independent review remains recorded and non-blocking.
- Prepared `mvp-0b-b3-rest-contracts` for the next dependency-ready functional
  lane. Scope covers the complete REST v1 boundary, CSRF/Origin protection,
  Problem Details, bounded health/readiness, allowlisted links, OpenAPI/
  Swagger, and generated TypeScript alignment.
- B3 explicitly reuses B2 job behavior and the working stack; it does not
  reopen completed POCs or observability verification.
- B3 artifact SHA256: proposal
  `f4933fad4744a1fc1ad82ab28034d6dd1cd6bef83d6532294169025d8fd3d1b3`,
  rest-contracts spec
  `f3e6e65aab3f16599356aa4807ad876c41ecb9a32365a493a54eadf734628562`,
  design
  `562e47415db4cfe3494fd2a271b43881df1321f667aba40184795d6479bb47a2`,
  tasks
  `b499d47a4350fa667266c4ad7bc24b7a199f013e779ad85d289d75bebc006bd2`.
- Strict OpenSpec validation passes. State: AWAITING_USER for combined G1/G2
  approval of the exact B3 artifacts before implementation.

## B3 implementation in progress — 2026-12-08

- User approved the exact B3 G1/G2 artifacts and implementation proceeded.
- Reconciled the canonical REST contract source with the working runtime:
  `job_id` path parameters, durable execution step history, optional health
  component detail, and actual link/error nullability now match the API.
- Existing runtime behavior was preserved: routes, CSRF/Origin rejection,
  Problem Details, bounded health/readiness, no-store responses, safe HTTPS
  links, Swagger, and generated TypeScript all passed their existing checks.
- Verification: backend contracts 9 PASS, backend unit 54 PASS, architecture
  3 PASS, migration check PASS, frontend contracts/types PASS, and focused
  live API checks PASS. POC03 and observability verification were not rerun.
- B3 result evidence: `execution/mvp-0b-b3-rest-contracts/result.md`.
- Independent code and security reviews PASS after targeted re-review. The
  generated-client check now regenerates from the canonical schema inside the
  checks container, and Nginx mutation limiting is scoped to diagnostic-create
  and retry routes with `Retry-After` only for 429 responses.
- B3 verification remains application-focused; POC03 and observability were not
  reopened. State: AWAITING_USER for B3 package acceptance before B4.

## B3 acceptance and B4 scope — 2026-12-08

- User approved B3 package acceptance after the independent code review and
  proportional security review both passed. B3 is accepted for continuation;
  the separate pending B1 independent review remains recorded and non-blocking.
- Prepared `mvp-0b-b4-ui-integration` as the next dependency-ready functional
  package. Scope is limited to the real REST-backed diagnostic screen, AppShell,
  bounded polling, retry/history/result states, actionable stale/unavailable
  handling, and disabled future navigation placeholders.
- B4 explicitly reuses the working backend, proxy, generated contract, and
  existing checks. It does not change backend APIs, telemetry retention,
  observability infrastructure, or completed POC evidence.
- B4 exact G1/G2 artifacts are prepared and strict validation passes. State:
  AWAITING_USER for approval of the exact B4 proposal, specs, design, and tasks
  before frontend implementation.

## B4 implementation — 2026-12-08

- User approved the exact B4 G1/G2 package and implementation proceeded.
- Delivered the generated-contract-typed diagnostic UI behavior, abortable and
  bounded polling, accepted-job recovery, manual retry generation fencing,
  stale history recovery, server-driven pagination, correct health mapping,
  and safe no-fabrication states. Existing frontend tests were reused; no new
  tests were created.
- Frontend unit (13), lint, type, format, build, and contract checks PASS.
  The rebuilt frontend bundle is served by the running application stack and
  its health route returns 200.
- Independent B4 code review and proportional security review PASS after
  targeted corrections. POC03 and observability verification were not rerun.
- Actual remaining capability: the existing browser runner cannot launch
  because its Playwright 1.55 image digest contains a 1.49 browser executable;
  its HTTP-only fixture also cannot exercise secure CSRF-cookie mutations.
  No further fixture troubleshooting was performed.
- State: IMPLEMENTATION COMPLETE / ACCEPTANCE BLOCKED only by the compatible
  HTTPS-capable browser runner; no B5 work started.

## B4 browser runner correction — 2026-12-08

- Root cause confirmed: the E2E dependency volume contained Playwright 1.49.1
  while the configured image and lockfile were 1.55.1. The disposable
  `e2e_node_modules` volume was replaced and seeded from the matching image.
- The checks-only E2E runner now uses loopback ingress, preserving the real
  application boundary and allowing secure CSRF-cookie behavior. The existing
  status assertion was narrowed to the diagnostic panel to avoid health-card
  badge ambiguity; no new test was created.
- `task frontend:e2e`: PASS — 1 test passed in 2.2s. No runtime service,
  observability configuration, retention policy, or POC evidence was changed.
- B4 state: implementation and browser verification complete; manual retry
  interaction remains the only unverified task before package acceptance.

## B4 acceptance — 2026-12-08

- One-off real browser verification completed the remaining manual-retry path:
  job `f273041a-ddd7-4dee-9cd6-962616415c85` failed, was opened from history,
  retried, and the accepted new generation reached a non-terminal state.
- User approved B4 continuation. B4 is complete; no POC03 or observability
  verification was repeated.

## B5 disposition — 2026-12-08

- The nominal next B5 package is the observability/proxy foundation. Its
  runtime infrastructure, seven-day retention settings, and simplified POC03
  evidence are already valid and accepted for the current MVP scope.
- Per user direction, B5 is not reopened, rebuilt, or reverified. No additional
  B5 implementation is dependency-ready without a changed requirement or
  concrete defect. The working application remains the delivered outcome.

## B1 reconciliation under current MVP-0 criteria — 2026-12-08

- The obsolete B1 aggregate QG-2 process and extended PoC matrix are
  superseded. Their historical OpenSpec tasks 4.1 and 4.2 remain unchecked and
  are explicitly not executed or relabeled PASS.
- Current minimal PoC criteria are satisfied by existing valid evidence:
  POC01 uses the user-approved custom Django/PostgreSQL outbox mechanism
  (`execution/mvp-0b/task-2.1-result.md`); POC02 has the accepted real Kafka,
  recovery, rebalance, and fencing evidence (`task-2.2-result.md`); POC03 is
  accepted under the single real-job smoke with fresh Jaeger/Loki/Prometheus,
  Grafana/Kafbat, and retained 7-day configuration recorded above; POC04 is
  represented by the production Flow/worker and durable-step evidence in
  `task-3.2-result.md` plus B2/B4 acceptance.
- No claim is made for the obsolete extended POC03 fixtures, a duplicated PoC
  battery, or an unexecuted aggregate B1 suite. B1 is no longer an aggregate
  implementation gate for the delivered application.

## B6 final application acceptance — 2026-12-08

- Prerequisites: B0 accepted; B2, B3, and B4 complete with exact artifacts,
  checks, and user acceptance; B5 working infrastructure and valid evidence
  preserved without re-verification.
- Integrated application evidence reused or refreshed: backend unit 54 PASS,
  REST contracts 9 PASS, architecture 3 PASS, migration/lint/format/type
  checks PASS, frontend unit 13 PASS, frontend contract/type/lint/format/build
  checks PASS, and real browser E2E 1/1 PASS against the running stack.
- The consolidated independent application review covered code, REST/CSRF
  trust boundaries, security, durable lifecycle/history, and real integration.
  Initial material finding (execution-history truncation/race) was corrected;
  targeted closure review returned PASS. Reviewer: independent code reviewer
  `01a254fb-ab42-7341-bea0-d0c18f6f31cb`.
- Verdict: PASS for the working MVP-0 application under the current minimal
  acceptance model. No deployment or MVP-1 transition is claimed.
- Genuine limitations: the historical full T01–T25/aggregate B1 regression
  process was not rerun because it is superseded and includes prohibited
  duplicate/extended PoC verification; formal remote deployment readiness and
  any future multi-user/trading functionality remain out of scope.

## Worker and outbox health probes — 2026-12-08

- Implemented durable PostgreSQL process heartbeats for the worker and outbox
  publisher. The worker maintains its heartbeat through FastStream lifecycle
  hooks; the publisher updates its heartbeat in its existing long-running
  loop. One-shot publisher mode does not create a persistent liveness claim.
- Aggregate health now reports `UP` for fresh worker/outbox heartbeats and
  `DOWN` with safe missing/stale details otherwise. Readiness, application
  behavior, telemetry evidence, and seven-day retention settings were not
  changed.
- Verification: existing backend unit suite `54 passed, 42 deselected`; Django
  system check PASS; migration drift check PASS; Ruff check and format check
  PASS. The affected backend image was rebuilt and only backend, publisher,
  and worker services were recreated.
- Running-stack verification: all Compose services running; proxied
  `/api/v1/system/health` returned HTTP 200 with aggregate `UP`, worker `UP`,
  outbox `UP`, database `UP`, Kafka `UP`, and telemetry `UP` with one fresh
  timestamp. No POC03 verification was repeated.
- Independent targeted closure review: PASS after resolving startup-grace,
  publisher-cadence, and worker-cadence findings. Reviewer:
  `01a25564-bc9b-7ef1-98bd-c4224b9ffeba`.
- Final verification: existing backend unit suite `54 passed, 42 deselected`,
  Django system check PASS, migration drift PASS, Ruff check/format PASS, UI
  HTTP 200, and proxied health HTTP 200 with worker/outbox UP. No additional
  test scenario or observability verification was created or run.

## Frontend feature modules Task 3 — 2026-12-08

- Moved application composition to `frontend/src/app/AppShell.tsx`. The
  entrypoint mounts the shell in React Strict Mode, imports the existing
  stylesheet, and keeps the two exports used by the existing tests.
- From the repository root at base `b323f604091008ec8e216a8db778d6a6d1cb322f`
  with the Task 1–3 working-tree sources, all five Compose checks exited 0:
  `task frontend:format-check`, `task frontend:lint`, `task frontend:types`,
  `task frontend:unit` (13 passed), and `task frontend:build` (36 modules).
- Parent runtime refresh completed: frontend image rebuilt and frontend plus
  ingress recreated. The served bundle is `index-DZ4QdAT6.js`; UI HTTP 200 and
  proxied health HTTP 200 were confirmed after refresh.
- Task evidence is in
  `.superpowers/sdd/2026-12-08-frontend-feature-modules/task-3-report.md`.
