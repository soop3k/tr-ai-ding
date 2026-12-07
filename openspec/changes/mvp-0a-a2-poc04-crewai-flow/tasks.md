# Tasks

## 1. Harness and compatibility

- [ ] 1.1 Add a pinned CrewAI/Python check image and verify the Flow API and dependency lock with `pip check`, compile, and Ruff.
- [ ] 1.2 Exercise the reusable backend Flow with contract tests proving it has no LLM/provider requirement, returns the exact checksum, and emits sanitized step evidence.

## 2. Real execution proof

- [ ] 2.1 Exercise a real FastStream handler with the Python-only Flow and PostgreSQL unit-of-work result persistence; verify commit-before-ACK and no false success on failure.
- [ ] 2.2 Prove timeout and controlled failure outcomes are bounded, sanitized, trace-correlated, and do not create a success effect.
- [ ] 2.3 Prove concurrent deliveries keep the event loop responsive and each delivery preserves its own durable result and ACK boundary.

## 3. Evidence and gates

- [ ] 3.1 Run the complete POC04 suite against real Kafka and PostgreSQL with exact dependency/image provenance, compile/lint checks, and strict OpenSpec validation.
- [ ] 3.2 Write exact-revision result evidence with checksum, step trace, timeout/failure, responsiveness, and 0B deferrals.
- [ ] 3.3 Complete independent code, security, and integration/E2E review and record QG-1/QG-2 PASS before dependent worker implementation.

## Workflow follow-up

- Obtain explicit G1 specification approval and a separate G2 detailed-plan approval before implementation.
- Archive only after QG-2 PASS at the integrated revision.

Historical 1.1/1.2 proof evidence is preserved; affected runner/source checks require rerun. Reverify POC03 against extracted tracing source before accepting dependent use. Revised source placement and exact plan approval reconciliation pending. No new gate verdict.
