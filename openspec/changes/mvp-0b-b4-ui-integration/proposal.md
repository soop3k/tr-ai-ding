# Proposal

## Why

The backend REST boundary and durable diagnostic lifecycle are now available, but the product still lacks the user-facing application slice that exercises them. B4 delivers the first usable browser workflow against the real stack so MVP-0 is an application rather than an API-only foundation.

## What Changes

- Add the approved dark compact AppShell and diagnostic screen with responsive navigation.
- Connect the UI to the generated REST contract for CSRF, diagnostic creation, status polling, history, and manual retry.
- Render real job progress, step/attempt history, completed checksum, safe failures, stale data, loading, and unavailable-backend states.
- Keep future MVP screens visible as clearly labeled disabled placeholders; do not fabricate domain data.
- Add bounded browser-level verification of the real proxied diagnostic flow using the existing check stack.

## Capabilities

### New Capabilities

- `diagnostic-ui`: Real browser interaction for creating and observing diagnostic jobs.

### Modified Capabilities

- `diagnostic-job`: Extend the existing user-facing contract with the required UI polling, retry, and error-state behavior.

## Impact

- `frontend/src` components, routing, API client usage, styles, and generated contract integration.
- Existing frontend check/e2e task wiring and documentation for the delivered screen.
- No backend route, persistence, observability, or retention-policy changes are expected.
