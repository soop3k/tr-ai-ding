# Tasks

## 1. Frontend shell and state model

- [x] 1.1 Build the dark compact AppShell, responsive navigation, diagnostic route, and labeled disabled placeholders; verify the production frontend build renders the shell without mock domain data.
- [x] 1.2 Implement typed REST client helpers for CSRF, create, status/history, and retry responses using the generated contract; verify TypeScript and lint checks pass.
- [x] 1.3 Implement the diagnostic state machine with loading, active, stale, terminal, unavailable, and safe Problem Details states; verify unit-level existing frontend checks cover the observable transitions without adding test-local runtime behavior.

## 2. Real diagnostic interaction

- [x] 2.1 Connect submission to the proxied REST API and render accepted job identity, progress, attempt/step history, checksum, trace link, and safe terminal errors; verify against the running application with a real diagnostic job. Existing E2E passes against the running stack.
- [x] 2.2 Add bounded adaptive polling and manual retry with cancellation and generation fencing; verify retry resumes polling and preserves prior history through the real API. One-off real browser verification passed for job `f273041a-ddd7-4dee-9cd6-962616415c85`.
- [x] 2.3 Add the required user-facing loading, stale, unavailable, and recovery affordances; verify no success/result content appears without a corresponding API response. Existing unit and E2E checks pass.

## 3. Integration and handoff

- [x] 3.1 Run the existing frontend lint, format, type, build, contract, and focused browser checks; record exact results without reopening POC03 or observability verification. All checks PASS, including E2E 1/1.
- [x] 3.2 Obtain independent code and proportional security review for the browser/API trust boundary, resolve findings within the approved correction budget, and record the result. Code review and security review PASS.
- [x] 3.3 Record exact-revision evidence and request B4 package acceptance before starting B5. User approved B4 continuation on 2026-12-08.

## Workflow follow-up

- Archive the change only after implementation, review, quality gates, and package acceptance are complete.
