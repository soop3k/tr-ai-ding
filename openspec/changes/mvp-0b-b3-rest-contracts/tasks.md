# Tasks

## 1. Reconcile the public boundary

- [x] 1.1 Inventory current URL routes, views, health/readiness probes, headers, OpenAPI schemas, and generated client types against the B3 spec; record concrete gaps without changing B2 behavior. Reconciled the existing runtime boundary and identified canonical schema drift plus no missing endpoint behavior.
- [x] 1.2 Confirm the approved route names, status codes, pagination, Problem Details, CSRF/Origin, no-store, and safe-link invariants with existing contract evidence. Existing contract suite and live API checks confirm the approved invariants.

## 2. Complete backend REST behavior

- [x] 2.1 Align canonical job/list/history/retry/status routes and representations with the approved REST and B2 contracts. Existing runtime routes and B2 step-history representations match the approved contract.
- [x] 2.2 Complete CSRF/Origin failure handling, idempotency validation, bounded dependency errors, cache/security headers, and safe Problem Details serialization. Existing implementation and contract evidence pass; no B2 behavior was changed.
- [x] 2.3 Reconcile aggregate health, live/readiness, component timestamps, stale/unknown states, and allowlisted HTTPS links. Existing bounded probes and link validation pass the focused contract/live checks.

## 3. Complete contract artifacts

- [x] 3.1 Update the canonical OpenAPI schema and Swagger exposure for the actual runtime behavior; verify schema parsing and route coverage. Reconciled job_id path parameters, execution step history, optional component detail, and required link/error fields.
- [x] 3.2 Regenerate or reconcile the TypeScript client from the canonical schema; verify no manual drift and all approved nullable/status states are represented. Existing generated client already matches the reconciled runtime schema and strict TypeScript checks pass.

## 4. Verify and integrate

- [x] 4.1 Run existing backend contract, unit, architecture, migration, lint/type, frontend contract/type, and focused live API checks; do not rerun POC03. Results are recorded in execution/mvp-0b-b3-rest-contracts/result.md.
- [x] 4.2 Obtain independent code review and proportional security review for the REST/trust boundary; resolve findings within the approved correction budget. Both reviews PASS after targeted re-review.
- [x] 4.3 Record exact-revision evidence and request B3 package acceptance before starting dependent B4 UI integration. User approved B3 package acceptance on 2026-12-08.
