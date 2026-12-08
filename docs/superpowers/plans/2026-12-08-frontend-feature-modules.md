# Frontend Feature Modules Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Split the frontend monolith into feature-first modules without changing MVP-0 behavior, API calls, styling, or user-visible copy.

**Architecture:** Keep `main.tsx` as the entrypoint that mounts `AppShell`. Move shell/navigation into `app/`, health, diagnostics, history, and backtesting into `features/`, and shared API/error/date/status helpers into `shared/`. Preserve the existing React state ownership inside each feature so the refactor changes locality, not runtime semantics.

**Tech Stack:** React 19, TypeScript, Vite, generated OpenAPI types, Vitest, ESLint, Prettier.

**Spec:** `docs/superpowers/specs/2026-12-08-frontend-feature-modules-design.md`

## Global Constraints

- Preserve existing REST URLs, generated OpenAPI types, polling, retries, and accessible labels.
- Preserve the current CSS selectors and visual output unless a selector must change to keep behavior identical.
- Keep tests in the existing test file; do not add new test scenarios.
- Do not add a state-management library or runtime dependency.
- Verify with the existing frontend format, lint, type, unit, and build checks.

## Review Focus

- Diagnostic polling and abort behavior must remain owned by the diagnostics module and retain existing stale/error recovery.
- History selection, execution pagination, and retry fencing must remain one coherent module and avoid stale updates after selection changes.
- Shared API errors and generated types must not be duplicated across feature modules.
- CSS class names and DOM semantics must remain stable so the existing styling and tests continue to work.
- The root entrypoint must remain a small mount-only module and must not regain feature state or request logic.

### Task 1: Shared frontend modules

**Files:**
- Create: `frontend/src/shared/api.ts`
- Create: `frontend/src/shared/formatting.ts`
- Create: `frontend/src/shared/StatusBadge.tsx`
- Modify: `frontend/src/main.tsx`

**Interfaces:**
- `api.ts` exports `ApiError`, `json<T>(response: Response): Promise<T>`, `csrf()`, and `mutate<T>(url: string, key: string, body: unknown): Promise<T>`.
- `formatting.ts` exports `makeIdempotencyKey()`, `date(value?: string | null): string`, and terminal status constants/types needed by feature modules.
- `StatusBadge.tsx` exports `StatusBadge({ status }: { status?: string | null }): JSX.Element` with the existing `status-chip` markup/classes.

- [ ] Move shared implementations without changing behavior or strings.
- [ ] Update imports in the remaining source while keeping the existing tests green.
- [ ] Run the existing frontend unit test command.

### Task 2: Feature modules

**Files:**
- Create: `frontend/src/features/health/HealthCards.tsx`
- Create: `frontend/src/features/diagnostics/DiagnosticPanel.tsx`
- Create: `frontend/src/features/history/History.tsx`
- Create: `frontend/src/features/backtesting/Backtesting.tsx`
- Modify: `frontend/src/main.tsx`

**Interfaces:**
- `HealthCards` accepts `{ value: Health | null }`.
- `DiagnosticPanel` accepts `{ refresh: () => void }`.
- `History` accepts `{ links: Links | null; refreshLinks: () => void }`.
- `Backtesting` accepts no props and preserves its current placeholder route.

- [ ] Move each feature implementation as a cohesive module, including its local state, effects, polling, and event handlers.
- [ ] Keep existing class names, ARIA labels, endpoint paths, and generated type imports unchanged.
- [ ] Remove duplicated constants/helpers from `main.tsx` after all imports are updated.
- [ ] Run the existing frontend unit, lint, and type checks.

### Task 3: Application composition and verification

**Files:**
- Modify: `frontend/src/app/AppShell.tsx`
- Modify: `frontend/src/main.tsx`
- Modify: `execution/mvp-0b/progress.md`

**Interfaces:**
- `AppShell` owns route selection, sidebar collapse state, health loading, and links loading, and composes the feature modules.
- `main.tsx` only imports styles, mounts `AppShell`, and contains no feature implementation.

- [ ] Move `AppShell` into `app/AppShell.tsx` and reduce `main.tsx` to the mount entrypoint.
- [ ] Run `task frontend:format-check`, `task frontend:lint`, `task frontend:types`, `task frontend:unit`, and `task frontend:build`.
- [ ] Rebuild only the frontend image and recreate frontend/ingress so the running application serves the refactor.
- [ ] Verify the UI and health endpoints return HTTP 200 and record actual results in progress.md.
