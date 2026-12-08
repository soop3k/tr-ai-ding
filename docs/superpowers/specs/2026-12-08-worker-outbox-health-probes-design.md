# Worker and outbox health probes

## Intent

Replace the current `UNKNOWN` worker and outbox health cards with bounded live
status for the long-running worker and outbox publisher processes. The probe
must distinguish an idle healthy process from a missing or stale process,
without claiming success when the process has not registered.

## Goals

- Persist a heartbeat for the worker and outbox publisher in PostgreSQL.
- Report `UP` only when the corresponding heartbeat is fresh.
- Report `DOWN` with a safe detail when a heartbeat is missing after the
  startup grace period or is stale.
- Preserve the existing aggregate-health response shape, readiness semantics,
  application behavior, and seven-day telemetry retention.

## Non-goals

- No changes to readiness, Kafka probing, telemetry, retention, or completed
  observability evidence.
- No new test scenarios or observability verification campaign.
- No process supervisor replacement or cross-container network probe.

## Approaches considered

1. Infer health from recent jobs and outbox activity. This cannot distinguish an
   idle healthy process from an absent process and risks false-green status.
2. Add durable PostgreSQL process heartbeats. This is the selected approach:
   each long-running process updates its own record, and the API checks a
   bounded freshness window. It is accurate during idle periods and uses the
   existing database boundary.

## Design

Add a small heartbeat model keyed by process role, with the last-seen timestamp
and an optional instance identifier. The worker updates its row after startup
and during its existing consumer loop; the outbox publisher updates its row in
its existing publish loop. Health reads both rows with a short database query
and applies a configured freshness threshold plus startup grace. Probe failures
remain bounded and are represented as `DOWN` or `UNKNOWN` according to whether
the process has registered yet; no credentials or internal errors are exposed.

The implementation will use the existing backend image, Compose commands, and
PostgreSQL volume. Only the affected backend/publisher/worker services will be
recreated after the migration is applied.
