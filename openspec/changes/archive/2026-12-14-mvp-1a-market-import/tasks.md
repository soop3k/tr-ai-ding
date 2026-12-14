# Tasks

## 1. Contracts and domain persistence

- [x] 1.1 Add market-data domain models and additive migrations for canonical instruments, provider mappings/status, candles, and import runs; verify migration drift and database uniqueness constraints.
- [x] 1.2 Add provider port, Yahoo Chart adapter, normalization/quality validation, bounded HTTP behavior, and safe typed errors; verify unit coverage for valid, empty, malformed, timeout, rate-limit, and unsupported-interval responses.
- [x] 1.3 Extend OpenAPI, REST serializers/views, generated TypeScript client, and configuration status endpoints for instruments, sources, imports, candles, and coverage; verify contract generation and REST integration against real persisted data.

## 2. Durable execution

- [x] 2.1 Register `MARKET_IMPORT` and `SOURCE_TEST` policies and command envelopes in the existing job registry/outbox/inbox path; verify accepted jobs return 202 with idempotent replay and no inline provider call.
- [x] 2.2 Implement the Python-only market import Flow and worker dispatch with durable step checkpoints, fencing, retry/timeout/cancel/recovery behavior, candle upsert, and import finalization; verify Kafka execution and no-LLM behavior on isolated data.
- [x] 2.3 Expose job graph, steps, attempts, result coverage, trace references, and safe errors through the existing system-job REST surface; verify successful, failed, retried, duplicate, and unavailable states.

## 3. Product UI

- [x] 3.1 Add the UI-19 source-data module with source status, instrument registration, source test, manual import form, polling, coverage, provenance, and honest loading/empty/error states; verify real REST behavior in the running stack.
- [x] 3.2 Add the UI-16 execution-monitor module with Python step graph, progress, history, retry, trace link, and bounded error/cost N/A presentation; verify it reuses real job data and preserves prior attempts.

## 4. Integrated acceptance

- [x] 4.1 Run applicable backend/frontend format, lint, type, unit, migration, contract, and security checks; verify only affected checks are rerun and existing MVP-0 observability evidence/retention is preserved.
- [x] 4.2 Run one real 1A import path through Compose, provider, PostgreSQL, Kafka/FastStream, Flow, REST, and UI; verify persisted candles, fresh job steps, trace correlation, safe errors, and no LLM calls where the environment permits.
- [x] 4.3 Obtain one independent integrated code review and proportional security review, resolve material findings, validate the change, and record the 1A acceptance result before moving to 1B.

## Workflow follow-up

- Archive this change only after acceptance and review are complete.
- Request explicit user approval before crossing from 1A to 1B, while continuing only independently approved work.
