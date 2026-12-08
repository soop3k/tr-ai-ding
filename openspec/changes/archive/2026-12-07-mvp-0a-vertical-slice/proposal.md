# Proposal

## Why

The repository is intentionally at a clean application baseline, but MVP-0 requires a real, observable diagnostic path before the remaining platform foundation can be built. MVP-0A provides that first vertical slice so framework, persistence, messaging, orchestration, and UI decisions are exercised against executable behavior.

## What Changes

- Add a Docker Compose application with React/Vite, Django/DRF, PostgreSQL, Kafka, a reverse proxy, and Jaeger.
- Add a real diagnostic job API and minimal UI that creates a job, polls its status, and displays a deterministic SHA-256 result.
- Persist jobs, attempts, outbox messages, inbox deduplication, and results with transactional boundaries and retry fencing.
- Publish and consume a real Kafka message through FastStream and execute the job through a Python-only CrewAI Flow without an LLM.
- Propagate trace correlation from REST through outbox, Kafka, worker, and Flow into Jaeger.
- Add unit, integration, BDD, and browser-level checks for the implemented slice.

## Capabilities

### New Capabilities

- `diagnostic-job`: Create, execute, observe, and retrieve a durable deterministic diagnostic job through the real application path.

### Modified Capabilities

None.

## Impact

Adds runtime source under `backend/` and `frontend/src/`, Compose and proxy configuration, native dependency manifests and lockfiles, database migrations, API contracts, and MVP-0A verification. The implementation uses the approved Django/DRF, React/TypeScript/Vite, PostgreSQL, Kafka/FastStream, CrewAI Flow, OpenTelemetry, Jaeger, and Go Task stack. MVP-0B features remain out of scope until the mandatory Agent Framework Review is accepted.
