# Tasks

- [ ] 1.1 Inventory existing provider port/capability/source models and jobs contracts; record exclusive worker paths and MVP-1B acceptance boundaries.
- [ ] 1.2 Add Twelve Data configuration/startup validation and sanitized adapter through the existing provider port; add deterministic malformed/auth/rate-limit/timeout tests.
- [ ] 1.3 Add Twelve Data capability discovery/source-test and capability-based route/fallback with explicit provider/feed/symbol provenance; add contract and integration tests.
- [ ] 1.4 Extend session-aware gap/quality/upsert behavior for the verified provider ranges; add duplicate, partial-range and unsupported-capability tests.
- [ ] 1.5 Add bounded `GET /api/v1/system/jobs` contract with filters, newest-first pagination, Problem Details validation and OpenAPI/generated-client updates.
- [ ] 1.6 Add UI-16 job history list, pagination/filter state, loading/empty/error states and links to existing job detail monitoring; add component tests and Playwright navigation.
- [ ] 1.7 Run real bounded smoke for each configured provider, recording unavailable/entitlement limitations without claiming unsupported coverage.
- [ ] 1.8 Run current-revision migrations, unit/component, contract, integration, BDD, Playwright, lint, type, security and Compose checks; obtain independent review and record acceptance evidence.
