# Tasks

## 1. Harness and dependency contract

- [x] 1.1 Create an isolated POC02 harness that starts or verifies real Kafka and PostgreSQL, records Python/FastStream/Django/driver/Kafka versions, and fails safely when prerequisites are unavailable.
- [x] 1.2 Inspect and test the installed FastStream subscriber, ACK, message metadata, and AsyncIO APIs; record exact dependency provenance and compatibility findings in the result report.

## 2. Inbox and processing probes

- [x] 2.1 Implement a project-owned PostgreSQL Inbox/effect adapter with unique `(message_id, consumer_name)`, immutable terminal outcomes, sanitized disposition fields, and tests for first delivery, duplicate delivery, and rollback.
- [x] 2.2 Implement a real FastStream/Kafka consumer probe that performs validation and database work without holding a transaction across broker awaits; verify ACK-after-commit and no ACK after rollback.
- [ ] 2.3 Add restart/rebalance and stale-generation probes; verify redelivery yields one committed effect and old/terminal generations are no-ops.
- [ ] 2.4 Add bounded timeout/transient retry and invalid-envelope probes; verify immediate later eligibility without `available_at`, delayed scheduling, DLQ, or replacement queue.

## 3. Evidence and gate readiness

- [ ] 3.1 Add focused tests covering every `faststream-inbox-consumer` requirement and run them against real Kafka/PostgreSQL.
- [ ] 3.2 Write the POC02 result report with exact revision, versions, commands, outputs, topic/group isolation, limitations, and dependent-package recommendation; verify strict OpenSpec validation.
- [ ] 3.3 Run independent code and security review on the exact integrated POC02 revision, record QG-1/QG-2 verdicts, and keep dependent worker implementation blocked until PASS.

## Workflow follow-up

- Obtain explicit G1 specification approval before implementation.
- Create and obtain separate G2 detailed-plan approval before writing POC02 code.
- Archive only after QG-2 PASS at the exact integrated revision.
