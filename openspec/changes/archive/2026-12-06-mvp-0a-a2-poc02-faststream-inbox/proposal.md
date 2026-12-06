# Proposal

## Why

POC01 proves the transactional Outbox seam, but the repository still lacks the
consumer-side contract required for a real asynchronous diagnostic worker. POC02
must prove that FastStream/Kafka delivery can safely cross Django transactions:
duplicates and restarts must not duplicate database effects, acknowledgements
must follow durable commit, and bounded immediate retry must not create stale
writes.

## What Changes

- Add an integration PoC for FastStream/AsyncIO with the real Kafka runtime from
  the approved Compose substrate.
- Define and verify an Inbox consumer contract keyed by `(message_id,
  consumer_name)`.
- Prove atomic Inbox claim/effect/finalization behavior with Django and
  PostgreSQL.
- Prove ACK-after-commit, duplicate delivery, rebalance/restart recovery,
  timeout, bounded retry, and manual recovery behavior.
- Preserve the approved Kafka envelope and `python-outbox-core` Outbox seam.
- Explicitly exclude delayed retry, DLQ, Celery, Redis, and replacement queues.

## Capabilities

### New Capabilities

- `faststream-inbox-consumer`: durable Kafka consumer processing with Inbox
  deduplication, transaction-safe effects, and acknowledgement ordering.

### Modified Capabilities

- None.

## Impact

- New test-only POC02 harness, Kafka probes, Django/PostgreSQL Inbox adapter,
  and result evidence under `tests/poc02/` and `execution/`.
- Uses the existing Kafka/PostgreSQL Compose substrate and pinned dependency
  inputs; no production job/worker implementation is authorized by this PoC.
- Establishes the contract consumed by later P3/P4 job and worker packages.
