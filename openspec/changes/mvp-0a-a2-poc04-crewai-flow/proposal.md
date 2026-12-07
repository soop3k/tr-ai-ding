# Proposal

## Why

POC01–03 prove the durable message, acknowledgement, and trace seams, but they
do not yet prove that an application job is executed through the mandated
CrewAI Flow boundary. POC04 is needed before dependent worker and job packages
so the system can demonstrate a deterministic Python-only step without an LLM
or a hidden handler bypass.

## What Changes

- Add an isolated, Docker-backed compatibility proof for CrewAI Flow with the
  pinned Python runtime and the existing FastStream/Django seams.
- Execute the deterministic SHA-256 step for `traiding-mvp0` through a real
  Python-only Flow and return the structured result.
- Prove controlled timeout and simulated failure behavior, including safe
  error classification and traceable step evidence.
- Prove that the FastStream handler awaits the Flow without blocking the event
  loop and persists the result through a short database unit of work.
- Keep LLM providers, API keys, delayed retry, DLQ, Redis, and replacement
  queues out of scope.

## Capabilities

### New Capabilities

- `crewai-python-flow-execution`: deterministic Python-only Flow execution,
  step evidence, bounded timeout/failure handling, and persistence boundary.

### Modified Capabilities

- None.

## Impact

- New test-only POC04 harness, pinned dependencies, Docker runner, contract and
  integration tests, and execution evidence under `tests/poc04/` and
  `execution/mvp-0a-a2-poc04-crewai-flow/`.
- No production worker, Django domain, Compose service, or public API changes
  are authorized by this change.
