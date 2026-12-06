# Requirements analysis — MVP-0

## Sources

- `specification/mvp-0/README.md`
- `specification/mvp-0/stage-a/{SCOPE,IMPLEMENTATION_PLAN,ACCEPTANCE_CRITERIA,AGENT_FRAMEWORK_REVIEW}.md`
- `specification/mvp-0/{REQUIREMENTS,ACCEPTANCE_CRITERIA,TESTING,POC,ARCHITECTURE,REST_API,WORKFLOWS}.md`
- Specialist report: `mvp-0-spec-analysis`

## Findings

- MVP-0 must execute as 0A → accepted Agent Framework Review → 0B → QG-3; 0B cannot begin implicitly.
- Current 0A acceptance is not met. A0/P0 foundation is present, but runtime, Django, PostgreSQL, Kafka, worker, Flow, REST, UI, and Jaeger are absent.
- 0A requires a real diagnostic vertical slice: atomic job/outbox, Kafka/FastStream delivery, Inbox deduplication, Python-only CrewAI Flow SHA-256 step, REST polling, basic retry/fencing, and Jaeger correlation.
- 0B completes reliability, full contracts/UI/telemetry/proxy, retention, full PoCs and T01–T25.
- Quality thresholds include 90% line coverage for domain and application/use cases, 80% backend overall, strict typing/lint/audit checks, Docker/Testcontainers, BDD and independent review.

## Constraints and exclusions

- Preserve A0; no Celery, Redis, DLQ, LLM, market data, business scheduler, pgvector, WebSockets/SSE, or automatic deployment.
- Nginx is the only public ingress; internal services expose no host ports.
- Kafka is at-least-once; exactly-once is an idempotent database effect only.
- POC incompatibility blocks dependent work and requires explicit user approval for alternatives.

## Material ambiguities to resolve in each package plan

- Exact 0A endpoint/proxy boundary versus the fuller 0B REST contract.
- Which proposed retry/timeout defaults are implemented in 0A versus completed in 0B.
- Whether durable step history is introduced in 0A or reserved for 0B.
- Exact dependency versions and Outbox/FastStream/CrewAI compatibility, to be established by PoCs before locking.

## BDD candidates

The existing `specification/mvp-0/tests/features/system.feature` scenarios are candidates, not evidence. The first A1 package must add runtime startup/readiness and migration-failure scenarios; dependent packages will implement the diagnostic, atomicity, delivery, deduplication, Flow, retry, UI, and trace scenarios.
