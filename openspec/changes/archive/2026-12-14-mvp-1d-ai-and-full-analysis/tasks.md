# Tasks

## 1. Budgeted model calls

- [x] 1.1 Add owned PostgreSQL migrations and LLM budget/usage services for UTC day/month reservations, immutable invocation identity, idempotent settlement, uncertain charges and separately expirable sanitized payloads. Verify transactional contention against both limits, missing pricing, ambiguous outcomes and no release without known non-charge on PostgreSQL.
- [x] 1.2 Add versioned YAML route and bounds configuration, env-only secrets, pinned LiteLLM and an accounted CrewAI adapter. Use the existing check image to verify fail-closed startup, one reservation and usage record per actual call, bounded eligible fallback, no dispatch after cancellation/budget denial, and no secret/private reasoning leakage. Depends on 1.1 for integrated dispatch; transport/config unit work can proceed independently.

## 2. Analysis execution and REST

- [x] 2.1 Add immutable AI/full input and output persistence, deterministic evidence-reference and Pydantic response validation, and normalized market-data/1C integration. Verify AI-only reuses the same instrument's frozen technical evidence, full runs acquire only missing compatible data, and missing fields/invalid references do not become fabricated findings. May proceed alongside group 1 through typed ports.
- [x] 2.2 Wire the two native Flows and YAML agents/tasks into the existing analysis job/messaging path after 1.2 and 2.1. Verify concurrency and synthesis join, explicit subset, no partial success on required failure, checkpoint-only retry, idempotency, cancellation fencing and durable sanitized poison handling for any new consumer on PostgreSQL/Kafka.
- [x] 2.3 Add and contract-test the start/configuration/run/snapshot endpoints and scoped budget/usage reads; update canonical OpenAPI and regenerate TypeScript. Verify bounded parameters, related evidence, request replay and conflict, safe errors and backward-compatible technical reads. Coordinate shared job/API changes with 2.2 before integration.

## 3. UI-16 and acceptance

- [x] 3.1 Add Polish UI-16 AI-only and full analysis actions, job polling/history links, result/evidence, and basic usage/budget states after the 2.3 contract is available. Verify component states and representative real REST-backed Playwright success and blocked paths, with only the external model transport replaced in repeatable runs.
- [x] 3.2 Add representative BDD and verify the integrated Flow, including full analysis with a retained successful branch on retry, no invalid synthesis, budget denial and unaffected Python-only runs; verify affected migration/Compose/build/static/contract/security checks and obtain independent code/security review. Reuse valid unchanged evidence; collect required coverage in the applicable test execution rather than a separate duplicate run. Thresholds: domain line coverage 90%, application/use-case line coverage 80%, backend overall coverage 80%.
- [x] 3.3 Demonstrate one bounded full run on the authorized runtime with a real separately approved, configured model route: persisted inputs and findings, parallel upstream steps then synthesis, actual sanitized usage and spend under the agreed cap. Record configuration/authorization blockers if the live run cannot be performed; do not substitute mocks for real acceptance. Obtain product acceptance before 1E.
