# MVP-0A independent integration/browser review

Date: 2026-12-07  
Revision observed: `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`  
Reviewer: independent `e2e_tester`

## Verdict

**BLOCKED** — no browser E2E PASS can be recorded for the current workspace.

## Checks and evidence

| Check | Result | Evidence |
|---|---|---|
| Compose configuration | PASS | `POSTGRES_DB=traiding POSTGRES_USER=traiding POSTGRES_PASSWORD=review-only KAFKA_KRAFT_CLUSTER_ID=MVP0A_REVIEW DJANGO_SECRET_KEY=review-only docker compose config --quiet` exited 0. |
| Docker availability | PASS | Docker server `29.1.3`; Compose `2.40.3+ds1-0ubuntu1`. |
| Configured browser runner | BLOCKED | `task frontend:e2e` invoked `docker compose --profile checks run --rm -T e2e-check npm run test:e2e`, then exited 201: `Missing script: "test:e2e"`. `frontend/package.json` has no `test:e2e` script, no Playwright dependency, and the repository has no Playwright config/spec files. |
| Direct browser script check | BLOCKED | `(cd frontend && npm run test:e2e)` exited 1 with the same missing-script error. Google Chrome exists on the host, but there is no configured test harness/specification to run. |
| Existing UI behavior tests | PASS (component-level only) | `(cd frontend && npm test)` passed 1 file / 5 tests, including CSRF request shape, polling to returned checksum, stale polling retry, terminal failure without invented checksum, and unavailable API error/retry UI. This is not browser or real Compose evidence. |
| Compose check-container UI tests | BLOCKED | `task frontend:unit` reached the configured container but Vitest failed before collection with `EROFS: read-only file system` while writing `/workspace/vitest.config.ts.timestamp-...mjs`; the source volume is read-only and the runner provides no writable Vite/Vitest cache/config path. |
| Current running stack root page | OBSERVED | `GET http://127.0.0.1:18080/` returned 200 and served the root AppShell. |
| Current running stack CSRF/proxy flow | FAIL | `GET http://127.0.0.1:18080/api/v1/system/csrf` and the trailing-slash variant both returned 404 HTML. The checked-out `backend/config/urls.py` defines `api/v1/system/csrf`, so the running backend image is stale relative to the workspace source. Consequently create-with-CSRF, proxy polling, and completed checksum cannot be verified against the current source. |

The approved deterministic checksum independently calculates to:

`924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5`

That value is a reference calculation only; it is not evidence that the browser displayed it.

## Recovery

1. Add the approved Playwright package, `test:e2e` script, config, and browser specs to `frontend/`; include real-proxy assertions for GET CSRF, POST create, status polling, and the exact checksum, plus the existing unavailable/error scenario if the browser test stack can induce it.
2. Make `e2e-check` executable against the isolated Compose stack (including a writable location for the test runner's generated config/cache). Do not use the already-running stack as the isolated E2E environment.
3. Rebuild and recreate the current Compose services from this workspace, then rerun the browser suite through `task frontend:e2e`. Record the exact stack revision/image build and test output before assigning PASS.

