# Design

## Context

B2 supplies durable jobs, attempts, steps, retry, fencing, and maintenance. The current Django presentation layer, OpenAPI document, generated TypeScript file, and contract tests already cover much of the route surface but need reconciliation as one public boundary. See proposal.md and the REST product specification for the target behavior.

## Goals / Non-Goals

**Goals:**

- Make runtime routes, OpenAPI, generated client types, and error/header behavior agree.
- Preserve no-store semantics, same-origin mutation protection, bounded probes, and safe serialization.
- Provide a stable API foundation for B4 UI integration.

**Non-Goals:**

- No changes to job execution semantics, Kafka, persistence retention, telemetry, proxy infrastructure, or POC evidence.
- No WebSockets/SSE, browser tokens, authentication redesign, or speculative API version.

## Decisions

1. **Keep the canonical OpenAPI source in the backend.** The schema remains the source for generated TypeScript; runtime views must conform rather than invent response shapes.

2. **Use one Problem Details adapter for API failures.** Centralizing safe error conversion keeps validation, CSRF, unknown-job, dependency, and method errors consistent without leaking framework exceptions.

3. **Keep readiness separate from aggregate health.** Readiness gates startup and returns dependency failure appropriately; aggregate health reports component degradation without falsely claiming the whole system is healthy.

4. **Validate configured links at the boundary.** Only HTTPS URLs without embedded credentials, query strings, or fragments are returned; invalid optional tool links are null.

5. **Generate or reconcile TypeScript from the canonical contract.** Manual drift is not accepted; the existing contract check remains the minimum verification.

## Risks / Trade-offs

- [Risk] Tightening route or header behavior can break existing clients. → Preserve current paths and response fields where valid, add compatibility checks, and document any intentional rejection.
- [Risk] Health probes can block API workers. → Keep bounded timeouts and isolate optional telemetry probes.
- [Risk] Generated-client changes can lag backend changes. → Update schema and generated types in the same task and run both contract checks.

## Migration Plan

Deploy backend and frontend contract changes together. Existing B2 jobs and data remain compatible. Roll back the application image as one unit if contract checks or the live API smoke fails; do not modify persistent volumes or monitoring configuration.
