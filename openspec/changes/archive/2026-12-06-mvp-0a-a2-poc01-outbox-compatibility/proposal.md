# Proposal

## Why

The MVP-0 diagnostic slice depends on durable, idempotent publication of commands from the database, but the repository currently has no verified transaction/outbox seam. POC01 must establish whether the approved `python-outbox-core` approach can preserve database atomicity and broker-delivery guarantees before production jobs, workers, or APIs are built.

## What Changes

- Add a focused integration proof for Django `transaction.atomic` with PostgreSQL and `python-outbox-core`.
- Verify that a domain record and its Outbox record commit or roll back together.
- Verify publisher acknowledgement ordering, crash windows, message key/header preservation, and immediate retry of unpublished records.
- Explicitly exclude delayed retry scheduling and `available_at` semantics from MVP-0.
- Record dependency versions, commands, results, evidence, limitations, and a PASS/FAIL recommendation.
- Define the narrow application port/Unit of Work seam that later 0A implementation may use.
- Do not add production Job Registry, REST endpoints, FastStream consumers, CrewAI Flow, UI, or full telemetry.

## Capabilities

### New Capabilities

- `transactional-outbox`: durable atomic creation and publication semantics for application commands backed by PostgreSQL and the approved outbox library.

### Modified Capabilities

- None.

## Impact

- A new OpenSpec capability and isolated PoC/integration tests under the MVP-0 test structure.
- Django/PostgreSQL transaction boundaries and the approved outbox dependency contract.
- Future backend Unit of Work and publisher adapters, without introducing production job behavior in this change.
- No public API or Compose topology change is authorized by this package.
