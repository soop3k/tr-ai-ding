# MVP-0A independent code review

Revision reviewed: eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2 plus the current uncommitted workspace files that make up the integrated slice.

## Verdict

**CHANGES_REQUIRED. Current-revision gate verdict: FAIL.** The focused backend suite passes, but the integrated slice has confirmed runtime defects in the UI and observability path, and mandatory 0A evidence is still missing. This is independent review evidence; the parent owns the final gate decision.

## Findings

### MVP0A-CR-001 — BLOCKER — UI loses the job identifier after polling

- Disposition: BLOCKER; owner: frontend implementation; deadline: before QG-2/current 0A release.
- Evidence: frontend/src/main.tsx:94-99 stores the raw status response with setJob(next). The backend status serializer at backend/jobs/presentation.py:42-57 returns id, while the frontend state and render path use job_id (frontend/src/main.tsx:12-21,177-181). The initial accepted response uses job_id at frontend/src/main.tsx:132-135, but the first successful poll replaces it with an object containing only id.
- Requirement: OpenSpec diagnostic-job “Expose status and result by polling”; stage-A A-AC02 and the UI requirement to show the returned job through the real polling path.
- Impact: after the first poll, the live screen displays — for Job ID even though the job is executing/completed. The current component tests do not assert this contract mismatch, so the passing UI suite does not catch it.
- Minimal fix: normalize the API status representation to the frontend model or use the backend id consistently; add a test that asserts the ID remains visible after a status response.

### MVP0A-CR-002 — BLOCKER — Required Jaeger/OTel trace path is not implemented

- Disposition: BLOCKER; owner: backend/Compose observability; deadline: before QG-2/current 0A release.
- Evidence: compose.yml defines PostgreSQL, Kafka, application, worker, frontend, and ingress only; there is no Jaeger/OTel collector service or exporter configuration (compose.yml:3-285). backend/config/settings.py has no Django/OTel instrumentation. The outbox writes only x-correlation-id (backend/jobs/application.py:49-68), while the worker reads trace_id (backend/jobs/worker.py:99,137) and therefore records “invalid” for normal messages. backend/telemetry/propagation.py is an unused helper; no runtime caller injects/extracts it.
- Requirement: OpenSpec trace-correlation requirement and stage-A A-AC06: REST → outbox → Kafka → worker → Flow trace available in Jaeger and correlated with the job; design goal explicitly includes Jaeger.
- Impact: the required end-to-end trace cannot exist in the current runtime, and API execution history exposes no valid trace ID. This is a missing production capability, not merely a missing test.
- Minimal fix: wire OTel instrumentation/exporter and Jaeger (or the approved collector), inject traceparent at the HTTP/outbox boundary, extract it in the FastStream consumer, create worker/Flow spans, persist the valid trace ID, and add an end-to-end correlation check.

### MVP0A-CR-003 — BLOCKER — Mandatory integrated acceptance evidence is incomplete

- Disposition: BLOCKER; owner: parent/integration; deadline: before QG-2/current 0A release.
- Evidence: execution/mvp-0/progress.md:45-46 records open Jaeger and reproducibility risks and QG-2 blocked. execution/mvp-0a-vertical-slice/tasks/2.2-result.md:26-32 records aggregate BDD collection failure (four errors). execution/mvp-0a-vertical-slice/tasks/4.1-result.md:38 records the configured frontend unit runner failing with EROFS; the current check reproduced that failure. No integrated E2E, Testcontainers atomicity/redelivery, trace, coverage, security, or A-AC08 PoC report is present in the MVP-0A execution evidence.
- Requirement: stage-A A-AC03, A-AC06, A-AC07, and A-AC08; specification/mvp-0/TESTING.md T03–T07/T14/T17/T21/T24 and required quality gates.
- Impact: the current revision cannot demonstrate the mandatory real-boundary behavior or acceptance threshold. Targeted backend tests passing (21 passed) and docker compose config --quiet passing do not substitute for the missing integrated checks.
- Minimal fix: refresh the configured runners so they execute against the current integrated revision, then record passing or explicitly blocking results for the required 0A checks; do not mark QG-2 PASS while these remain absent.

### MVP0A-CR-004 — REQUIRED_BEFORE_RELEASE — Frontend check runner is not executable as configured

- Disposition: REQUIRED_BEFORE_RELEASE; owner: frontend/task-runner; deadline: before QG-2/current 0A release.
- Evidence: current command docker compose --profile checks run --rm --no-deps -T frontend-check npm run test:unit exits 1 because Vitest tries to write /workspace/vitest.config.ts.timestamp-*.mjs on the read-only mount. The same limitation is acknowledged in execution/mvp-0a-vertical-slice/tasks/4.1-result.md:38.
- Requirement: configured Docker test runners and stage-A A-AC07; checks must be runnable from the repository workflow.
- Impact: the documented project runner cannot verify the frontend unit suite. A separately launched writable image passed historically, but that is not evidence that the configured runner is repaired.
- Minimal fix: mount only source read-only while giving Vitest a writable config/cache location, or make the runner use a writable workspace; rerun and record the exact configured command.

### MVP0A-CR-005 — BLOCKER — Invalid Kafka records can poison a partition indefinitely

- Disposition: BLOCKER; owner: messaging/worker implementation; deadline: before QG-2/current 0A release.
- Evidence: `backend/messaging/consumer.py:15-34` passes an unvalidated dictionary directly to `JobWorker.process_message()`. A malformed envelope or invalid UUID raises at `backend/jobs/worker.py:144-145`; the handler does not catch/classify it, so it never ACKs and FastStream will redeliver the same record indefinitely. There is no strict envelope validation, sanitized diagnostic record, counter, or durable resolution path.
- Requirement: `specification/mvp-0/KAFKA_EVENTS.md:8,17,19` requires strict Pydantic validation and defines sanitized handling plus commit after durable resolution for unknown schema/invalid JSON.
- Impact: one malformed command can permanently block later valid commands on that Kafka partition, violating the required real messaging boundary.
- Minimal fix: validate the envelope before business processing; persist or otherwise durably record a sanitized invalid-message outcome and then ACK it, while preserving no-ACK redelivery for transient DB/broker failures. Add a malformed-record-followed-by-valid-record regression test.

### MVP0A-CR-006 — REQUIRED_BEFORE_RELEASE — Health is a false-green API-only response

- Disposition: REQUIRED_BEFORE_RELEASE; owner: backend/UI implementation; deadline: before QG-2/current 0A release.
- Evidence: `backend/config/health.py:34-47` always returns `status: UP` with only an API component and does not check Kafka, publisher, worker, or telemetry. The live integrated response at `http://127.0.0.1:18080/api/v1/system/health` was `{"status":"UP",..."components":[{"name":"api","status":"UP"}]}`. The UI hard-codes `API UNKNOWN` at `frontend/src/main.tsx:254-256`.
- Requirement: `specification/mvp-0/REST_API.md` requires truthful component statuses and no false green health; stage-A scope includes minimal health.
- Impact: operators cannot distinguish a healthy HTTP process from a broken diagnostic path, masking the failure this slice is meant to expose.
- Minimal fix: add bounded dependency probes and truthful UP/DOWN/DEGRADED/UNKNOWN aggregation, then render the returned health state or an explicit unavailable state in the UI.

### MVP0A-CR-007 — REQUIRED_BEFORE_RELEASE — Kafka consumer-group identity is not the approved contract

- Disposition: REQUIRED_BEFORE_RELEASE; owner: messaging/contract owner; deadline: before QG-2/current 0A release.
- Evidence: `backend/messaging/consumer.py:26-29` uses `group_id="worker-system-diagnostics"`. The normative contract names `traiding.system.diagnostics.v1` at `specification/mvp-0/KAFKA_EVENTS.md:2` (its message table also says `worker-system`, so the document needs one reconciled canonical value).
- Requirement: stable approved Kafka consumer-group identity in `KAFKA_EVENTS.md`.
- Impact: a deployment or operational tool using the approved group will not share offsets with this worker; changing the group later can replay commands and complicate recovery.
- Minimal fix: reconcile the documented ambiguity through the approved contract, use the canonical value in the subscriber, and add a registration/configuration assertion.

## Positive current-revision evidence

- git diff --check: PASS.
- docker compose config --quiet: PASS.
- docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest tests/jobs tests/messaging -q: PASS, 21 tests.
- Frontend typecheck: PASS. Frontend unit runner: FAIL as described above.
- The execution report records a real Compose Kafka/FastStream diagnostic completion, which supports the basic happy path but does not close the findings above.
- The current worker logs confirm FastStream is consuming under `worker-system-diagnostics`; they do not provide evidence of strict invalid-message handling or approved trace correlation.

## Review boundary

No source files were changed. No security finding is asserted here beyond the concrete runtime/contract gaps above; auth hardening and dependency audit concerns remain with the applicable security review. No finding is raised for later MVP-0B UI breadth because stage-A explicitly defers full history and recovery UI.
