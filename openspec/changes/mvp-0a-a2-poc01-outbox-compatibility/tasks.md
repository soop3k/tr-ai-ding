# Tasks

## 1. PoC harness and dependency inspection

- [x] 1.1 Add an isolated POC01 test harness that boots Django against PostgreSQL and records exact Python, Django, PostgreSQL, driver, and `python-outbox-core` versions; verify the harness fails clearly when the required database or runner is unavailable.
- [x] 1.2 Inspect and document the approved outbox library's storage, publisher acknowledgement, message metadata, and immediate retry APIs without changing the approved architecture; verify findings are captured in the PoC report with source/version references.

## 2. Transaction and publication probes

- [x] 2.1 Implement the commit/rollback probe proving domain state and Outbox enqueue are atomic; verify both success and rollback scenarios against real PostgreSQL.
- [x] 2.2 Implement publisher acknowledgement probes for broker rejection, missing acknowledgement, and successful acknowledgement; verify unpublished records remain retryable and published marking occurs only after acknowledgement.
- [x] 2.3 Implement the crash-after-ack/restart probe; verify duplicate delivery is possible but stable message identity, key, payload, and supported headers are preserved.
- [x] 2.4 Implement the immediate retry probe; verify an unpublished record remains selectable on a later bounded sweep without requiring `available_at`, and do not add a replacement scheduler.

## 3. Evidence and gate readiness

- [x] 3.1 Add focused tests for every `transactional-outbox` requirement and verify the test command reports each scenario with no hidden mocks for database transaction behavior.
- [x] 3.2 Write the POC01 result report with exact revision, commands, outputs, versions, evidence paths, PASS/FAIL/BLOCKED verdict, limitations, and dependent-package recommendation; verify `openspec validate mvp-0a-a2-poc01-outbox-compatibility --type change --strict --no-interactive` passes.
- [ ] 3.3 Run independent code and security review of the exact integrated PoC revision and record QG-1/QG-2 evidence; verify no dependent production package starts unless POC01 is PASS.

## Workflow follow-up

- Obtain explicit G1 specification approval for this exact artifact set before implementation.
- After G1 approval, create and obtain separate detailed G2 implementation-plan approval before writing PoC code.
- Archive only after implementation, tests, independent review, and QG-2 PASS at the exact integrated revision.
