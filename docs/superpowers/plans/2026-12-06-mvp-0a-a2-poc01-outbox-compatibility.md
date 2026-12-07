# A2-P01 POC01 Outbox Compatibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove the approved Outbox approach preserves PostgreSQL transaction atomicity and broker publication semantics before dependent 0A production work begins.

**Architecture:** Build an isolated integration harness around the existing Django runtime and a real PostgreSQL database. Keep the approved outbox library behind a narrow test adapter/Unit of Work seam; use a deterministic broker probe only to exercise acknowledgement and crash windows, never as a replacement queue.

**Tech Stack:** Python 3.12, Django 5.2, PostgreSQL 16, psycopg, pytest, the approved `python-outbox-core` package, and Docker Compose for isolated execution.

**Spec:** `openspec/changes/mvp-0a-a2-poc01-outbox-compatibility/{proposal.md,design.md,specs/transactional-outbox/spec.md,tasks.md}`

## Global Constraints

- Use the approved `python-outbox-core` approach; replacing it requires explicit user approval.
- Use real PostgreSQL and Django `transaction.atomic` behavior; mocks cannot substitute for transaction evidence.
- Never hold a database transaction open across broker/network awaits.
- Preserve at-least-once delivery semantics; stable message identity and downstream idempotency are required for duplicates.
- Do not add production Job Registry, REST, FastStream, CrewAI, UI, telemetry, custom queue, retry topic, or DLQ in this package.
- Missing Docker, Go Task, or required dependency capability is BLOCKED, not PASS or PASS WITH LIMITATIONS.

## Review Focus

- Rollback after an Outbox enqueue: verify domain state and Outbox state disappear together.
- Broker rejection or missing acknowledgement: verify the Outbox record remains retryable and unpublished.
- Crash after broker acknowledgement: verify duplicate delivery preserves stable message identity and does not claim exactly-once delivery.
- Message metadata: verify key, payload identity, trace/correlation headers, and timestamps are not silently rewritten.
- Immediate retry: verify an unpublished record remains selectable on a later bounded sweep without requiring `available_at`.

### Task 1: Inspect the approved library and build the isolated harness

**Files:**
- Create: `tests/poc01/conftest.py`
- Create: `tests/poc01/support/django_probe.py`
- Create: `tests/poc01/support/broker_probe.py`
- Create: `tests/poc01/test_library_contract.py`
- Create: `tests/poc01/README.md`
- Modify: only the test dependency input/lock if the approved package is explicitly added after compatibility is established

**Interfaces:**
- Consumes: existing Django settings and Compose PostgreSQL connection configuration.
- Produces: a test-only `OutboxProbe` adapter with explicit `enqueue(...)`, `publish_once(...)`, and `retry_unpublished(...)` behavior; exact library/version evidence for later tasks.

- [ ] **Step 1: Write the failing library-contract tests** covering storage API availability, transaction integration, publication acknowledgement, metadata fields, and immediate retry discovery.
- [ ] **Step 2: Run the focused contract tests** with the required isolated environment and record the initial failure or BLOCKED reason.
- [ ] **Step 3: Implement only the test harness and adapter seam** in the listed test support files; keep library-specific imports and schema details inside the adapter.
- [ ] **Step 4: Run `pytest tests/poc01/test_library_contract.py -vv`** and verify the installed package exposes every capability needed by the spec or returns a deterministic compatibility failure.
- [ ] **Step 5: Record exact versions and environment details** in `tests/poc01/README.md`; verify no production runtime file or public Compose service changed.

### Task 2: Prove atomicity and publication failure windows

**Files:**
- Create: `tests/poc01/test_outbox_atomicity.py`
- Create: `tests/poc01/test_outbox_publication.py`
- Modify: `tests/poc01/support/django_probe.py`
- Modify: `tests/poc01/support/broker_probe.py`

**Interfaces:**
- Consumes: `OutboxProbe` from Task 1.
- Produces: deterministic evidence for transaction commit/rollback, broker rejection, acknowledgement ordering, and crash-after-ack restart behavior.

- [ ] **Step 1: Write failing atomicity tests** named `test_domain_and_outbox_commit_together` and `test_domain_failure_rolls_back_outbox`; assert durable PostgreSQL state after each transaction.
- [ ] **Step 2: Run the atomicity tests** against isolated PostgreSQL and verify they fail for the missing probe behavior rather than passing on mocks.
- [ ] **Step 3: Implement the minimum probe transaction flow** using Django `transaction.atomic`; keep broker calls outside the database transaction.
- [ ] **Step 4: Write failing publication tests** named `test_rejection_keeps_outbox_pending`, `test_ack_precedes_published_mark`, and `test_crash_after_ack_preserves_message_identity`.
- [ ] **Step 5: Implement deterministic broker outcomes** for reject, acknowledge, and interrupt-before-mark scenarios; verify key, payload, and headers are captured unchanged.
- [ ] **Step 6: Run `pytest tests/poc01/test_outbox_atomicity.py tests/poc01/test_outbox_publication.py -vv`** and verify all scenarios pass against real PostgreSQL.

### Task 3: Prove immediate retry, document result, and prepare QG evidence

**Files:**
- Create: `tests/poc01/test_outbox_retry.py`
- Create: `execution/mvp-0a-a2-poc01-outbox-compatibility/results/POC01.md`
- Create: `execution/mvp-0a-a2-poc01-outbox-compatibility/tasks/P01/context.md`
- Modify: `tests/poc01/README.md`

**Interfaces:**
- Consumes: Task 1 library evidence and Task 2 durable probe results.
- Produces: exact-revision POC01 result report and task-level evidence for QG-1/QG-2.

- [ ] **Step 1: Write failing immediate-retry tests** named `test_unpublished_message_is_selectable_on_later_sweep` and `test_retry_does_not_require_available_at`.
- [ ] **Step 2: Run the immediate-retry tests** and verify the approved library can reselect unpublished records without a delayed scheduler.
- [ ] **Step 3: Add the minimal retry probe** and verify repeated selection is bounded and preserves message identity; do not implement a replacement scheduler.
- [ ] **Step 4: Run the complete POC01 suite** with `pytest tests/poc01 -vv`, the repository foundation checks, and the isolated container command available in the approved environment; record exact exit codes.
- [ ] **Step 5: Write `POC01.md`** with revision, versions, commands, outputs, evidence paths, requirement mapping, limitations, and PASS/FAIL/BLOCKED recommendation.
- [ ] **Step 6: Run strict OpenSpec validation** with `openspec validate mvp-0a-a2-poc01-outbox-compatibility --type change --strict --no-interactive` and `git diff --check`; both must pass before QG-2 review.

### Integration and review

- [ ] Integrate Tasks 1–3 sequentially because all tests share the same PoC adapter and evidence contract.
- [ ] Obtain independent code and security review on the exact integrated revision; reviewers must inspect transaction boundaries, dependency/source integrity, metadata handling, and failure-window evidence.
- [ ] Request merge approval only after QG-2 PASS; archive the OpenSpec change only after the integrated revision and archive diff are re-verified.
