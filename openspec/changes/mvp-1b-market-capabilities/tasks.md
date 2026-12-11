# Tasks

> **SUPERSEDED — DO NOT IMPLEMENT OR RESUME THIS TASK LIST.** The consolidated approved scope and current task ledger are in `../mvp-1b-provider-and-job-history/`. Checked items and their historical evidence below remain unchanged for audit/history; they are not current implementation authorization. Do not execute remaining unchecked tasks in this Yahoo-based proposal.

## 1. Shared provider and persistence

- [x] 1.1 Extract the shared provider port and capability/value contracts from the Yahoo adapter; verify existing Yahoo import behavior remains green.
- [x] 1.2 Implement the Twelve Data adapter with environment-only credentials, bounded HTTP, search, candles, quote, fundamentals, typed errors, and safe `NOT_CONFIGURED`; verify adapter checks and config behavior.
- [x] 1.3 Add any additive quote/fundamental/provenance fields and migrations required by the approved contract; verify migration drift and natural-key constraints.

## 2. Application behavior and API

- [ ] 2.1 Add capability-aware provider selection and one compatible fallback attempt with source/reason provenance; verify unavailable-primary and no-fallback paths.
- [ ] 2.2 Add bounded search, quote, and fundamentals REST endpoints and update instrument registration to require explicit identity; verify OpenAPI and generated client remain synchronized.
- [ ] 2.3 Extend source status and import responses for both providers, missing fields, fallback reasons, and capability limits; verify safe errors never expose credentials.

## 3. Product UI

- [ ] 3.1 Extend the source-data module for two-provider status, capabilities, search results, and explicit venue/currency/type selection; verify loading, unavailable, and not-configured states.
- [ ] 3.2 Extend the import/detail views for quote, fundamentals, provenance, and fallback explanations; verify the UI renders real REST data and missing fields honestly.

## 4. Integrated acceptance

- [ ] 4.1 Run affected backend/frontend format, lint, type, unit, migration, contract, and security checks; verify MVP-0 evidence and seven-day retention are unchanged.
- [ ] 4.2 Run one real Twelve Data smoke in its configured capability range and one real Yahoo/Twelve fallback or explicit unavailable path; verify persisted provenance and no fabricated data.
- [ ] 4.3 Obtain one independent code/security review, resolve material findings, and record the 1B acceptance result before moving to 1C.

## Workflow follow-up

- Archive this change only after 1B acceptance and review.
- Request explicit product approval before crossing from 1B to 1C.
