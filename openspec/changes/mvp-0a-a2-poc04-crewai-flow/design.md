# Design

## Context

POC01 provides the Outbox compatibility boundary, POC02 provides the real
FastStream manual-ACK/InBox boundary, and POC03 provides trace propagation and
Jaeger evidence. This change is an isolated vertical proof with reusable Flow source in the backend for the mandatory
0A CrewAI boundary; production worker and domain implementation remain later
packages.

## Goals / Non-Goals

**Goals:**

- Pin and verify a CrewAI version/API compatible with Python 3.12.
- Exercise a real Python-only Flow, deterministic checksum, timeout, failure,
  trace evidence, and commit-before-ACK persistence using isolated services.
- Prove event-loop responsiveness with concurrent deliveries.

**Non-Goals:**

- LLM calls, provider credentials, prompts, agents, production worker code,
  full retry/recovery/lease/fencing, delayed scheduling, DLQ, Redis, or API/UI.

## Decisions

- Use a minimal CrewAI Flow with a Python method/tool as the only execution
  step. This proves the framework seam while making network calls impossible in
  the acceptance path.
- Keep only the harness and test fixtures test-owned and isolated. Import the real
  Flow from `backend/diagnostics/flow.py` and use the POC02 transaction patterns.
  Reusable tracing helpers are in `backend/telemetry/propagation.py`.
  No fallback fake CrewAI or Pydantic runtime.
- Use a bounded async timeout around the Flow and fixed sanitized error codes;
  exporter/trace failure must not change database or ACK correctness.
- Persist step evidence and result in one short transaction, then invoke manual
  ACK. No transaction remains open across Flow execution, broker awaits, or
  telemetry export.

## Risks / Trade-offs

- [CrewAI API drift] → pin the exact wheel set, record the API probe, and fail
  the isolated runner if the Flow contract changes.
- [Framework startup overhead] → measure the concurrent probe and keep the Flow
  object reusable within the disposable process.
- [Test seam differs from production composition] → explicitly defer production
  worker/domain wiring to the dependent A3 package and require this proof before
  that package starts.

## Migration Plan

No production migration. Runtime image composition and application worker wiring remain dependent packages. Archive the change only after independent code,
security, and integration review PASS; then use its capability spec as the
contract for the A3 worker package.
