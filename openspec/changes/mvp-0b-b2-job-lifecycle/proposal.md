# Proposal

## Why

The working MVP-0 diagnostic path can execute a job, but the remaining B2 scope must make that lifecycle useful as an application feature: users and operators need durable attempt/step history, bounded recovery, and predictable cleanup. This is the next dependency-ready functional increment after B0 and the verified POC01/02/04 capabilities.

## What Changes

- Complete the durable job lifecycle for success, recoverable failure, terminal failure, timeout, interruption, and manual retry.
- Expose attempt and step history with safe results, errors, trace identifiers, and fencing state.
- Preserve atomic outbox/inbox behavior while making retry generations and stale attempts observable and non-resumable.
- Run maintenance for expired leases and terminal technical-job retention without deleting pending work or replay-protection records prematurely.
- Add the application-level status and recovery behavior needed by the later REST/UI increments.

## Capabilities

### New Capabilities

- `job-maintenance`: bounded lease recovery and terminal technical-job retention.

### Modified Capabilities

- `diagnostic-job`: extend the existing diagnostic job contract with complete attempt/step history, explicit recovery states, and manual retry behavior.

## Impact

- Affected backend jobs domain/application/presentation, worker and maintenance commands, migrations, REST representations, and generated API types where contracts change.
- Reuses the existing Django/PostgreSQL/Kafka/CrewAI runtime and accepted POC evidence; no new infrastructure, observability fixture, or external dependency is introduced.
- The independent B1 review remains recorded as pending and does not block this implementation lane; B2 acceptance still requires its own proportional review and checks.
