# Tasks

## 1. Worker delivery and limits

- [x] 1.1 Add market-data and analysis worker services using the common runtime image and registry. Implement fixed domain delivery lanes and legacy queued-command compatibility; verify Compose startup, migrations, legacy diagnostic execution and one-owner delivery on isolated PostgreSQL/Kafka.
- [x] 1.2 Enforce separate bounded import, Python and LLM admission and shared provider request/concurrency limits across both workers. Test competition between imports and full analysis, budget denial without disabling Python work, and preservation of configured provider capability boundaries.

## 2. Monitoring contracts and UI-16

- [x] 2.1 Complete bounded job/step/attempt detail, filter and statistics reads in the existing REST namespace, with safe trace/evidence/usage references. Test pagination, filter limits, actual aggregation (including unknown and expired data), Problem Details and no disclosure. Update canonical OpenAPI and regenerate the TypeScript client.
- [x] 2.2 Complete the Polish UI-16 active-work view, accessible graph and table, detailed attempt history, filters, trace links, KPI and usage trends, and adaptive REST polling. Verify keyboard interaction, selection persistence, distinct stale/empty/unknown states and REST-backed Playwright navigation.
- [x] 2.3 Add server-validated per-run role/model/parameter controls and reuse existing retry/cancel controls without adding recovery actions or changing job lifecycle policy. Verify rejected overrides enqueue nothing, accepted choices are frozen with the run, global defaults remain unchanged, and configured/unconfigured/budget-blocked and cancellation paths are covered in components and representative Playwright.

- [x] 2.4 Present saved technical runs as a four-tab report, verify final-candle evidence, bounded history and execution navigation, and capture the browser report.

## 3. Final MVP-1 acceptance

- [x] 3.1 Run the required final regression through guarded project tasks once for the candidate revision, including coverage (90% domain line, 80% application/use-case line, 80% overall), migration, build, contract, lint, type, security and integrated BDD/Playwright checks. Obtain independent review and record actual results and limitations in the existing progress record.
- [x] 3.2 Demonstrate end-to-end UI-16 monitoring, existing cancellation behavior and worker limits in the authorized isolated runtime. Reuse unchanged real provider/model evidence and run new external calls only when needed and separately authorized. Record results and known limitations; obtain final product acceptance before archive/publish and do not start MVP-2.

Worker/job recovery enhancements, retention changes and Kafka dead-letter handling are excluded. Verify that the worker split does not regress existing lifecycle or retention behavior; do not extend either policy.

## Workflow follow-up

- After final acceptance, reconcile and archive accepted OpenSpec changes, commit and publish the accepted branch per AGENTS.md. Merge and deployment still need separate approval.
