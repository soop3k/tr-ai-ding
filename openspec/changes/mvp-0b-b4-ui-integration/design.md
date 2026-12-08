# Design

## Context

The frontend is a Vite/React shell behind the existing Nginx proxy. B3 exposes the REST v1 routes, CSRF endpoint, retry action, step history, safe Problem Details, and generated TypeScript contract. The design therefore keeps business behavior in the backend and makes the browser a thin REST client.

## Goals / Non-Goals

**Goals:**

- Deliver one polished diagnostic workflow and the approved application shell.
- Use generated API types and one explicit UI state model for loading, active, stale, terminal, and unavailable states.
- Keep polling bounded and cancelable across navigation or retry.
- Exercise the real proxy and backend in the existing frontend check/e2e stack.

**Non-Goals:**

- No WebSocket/SSE, direct database/Kafka access, mock API, or new backend endpoint.
- No implementation of future market, portfolio, recommendation, or trading screens.
- No observability infrastructure changes or repeated POC03 verification.

## Decisions

- **REST client boundary:** Centralize fetch, CSRF acquisition, Problem Details parsing, and generated types in the existing frontend source. This preserves the approved REST-only architecture; a state library would add complexity without a second consumer.
- **State machine:** Represent the selected job and request lifecycle explicitly rather than scattering booleans. This makes stale data and retry generation changes distinguishable and prevents success from being rendered after an error.
- **Adaptive polling:** Start with a short interval while pending/running, back off within a fixed maximum, stop on terminal state, and cancel timers on unmount or a newer generation. This provides responsive feedback without an unbounded request loop.
- **Navigation:** Use the existing browser/runtime setup and a small route-aware shell. Future navigation entries remain disabled or explanatory placeholders; they do not require a routing framework until multiple live screens exist.
- **Visual system:** Reuse the current CSS/build setup and define compact dark tokens locally. Avoid adding a component framework or asset pipeline for this single MVP screen.

## Risks / Trade-offs

- [Polling may miss a transition during a transient outage] → Preserve the last response as stale, expose retry, and resume from the same job identifier.
- [Generated contract changes can break UI compilation] → Run the canonical regeneration/compare check and TypeScript check before integration.
- [A real backend can be unavailable during browser use] → Keep unavailable and Problem Details states first-class and never synthesize result data.

## Migration Plan

Deploy the frontend image with the new static bundle and recreate only the frontend/ingress boundary if the running stack serves an older bundle. Rollback is the prior frontend image and source bundle; no database or backend migration is required.
