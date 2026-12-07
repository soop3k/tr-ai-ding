# POC01 P01.1 compatibility harness

This package is the isolated, test-only compatibility harness for the approved
`python-outbox-core==0.1.0` dependency. It boots Django against the real
PostgreSQL instance named by `POC01_DATABASE_URL` (default:
`postgresql://traiding:change-me-local-only@127.0.0.1:15432/traiding`) and
prints the Python, Django, psycopg, PostgreSQL, and outbox-library versions.

The contract checks establish these facts for P01.1:

- `IOutboxRepository` is an async persistence abstraction; `add_event` does
  not commit, so a later adapter can keep database transaction ownership.
- `IEventPublisher.publish` is an async broker-agnostic port.
- `IOutboxEvent` exposes a stable event identity and aggregate-based partition
  key.
- The package does not expose delayed retry selection: `get_unpublished` has
  only `limit` and `offset`, with no `available_at` boundary. This is the
  approved MVP-0 contract: unpublished messages are retried on a later bounded
  sweep, with no replacement queue or scheduler.

Atomic commit/rollback, broker acknowledgement ordering, and crash/restart
probes are intentionally outside P01.1 and belong to P01.2/P01.3.

## Dependency provenance

The direct dependency is installed from the configured Python Package Index
with `python-outbox-core==0.1.0`. The resolved artifact is
`python_outbox_core-0.1.0-py3-none-any.whl` with SHA-256
`a2310d54fab48deb93e3192c0fabe422f362a30dbbf7fba3664578e90fd6bf42`.
`requirements.txt` pins both the version and this artifact hash; reproduce the
direct artifact installation with
`pip install --no-deps --require-hashes -r tests/poc01/requirements.txt` and
install its transitive dependencies from the repository's normal backend
dependency set.

The PoC intentionally supplies a project-owned PostgreSQL adapter implementing
the async interfaces exposed by `python-outbox-core`; version 0.1.0 provides
interfaces and event models, not a concrete Django/PostgreSQL repository. The
adapter is therefore the compatibility subject for transaction and metadata
probes, while the package API contract is checked separately.
