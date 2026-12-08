# Proposal

## Why

B2 now provides the durable job lifecycle needed by clients, but the public REST surface still needs one coherent, machine-readable contract for the application and UI. Completing B3 now gives frontend work a stable API boundary and makes CSRF, safe errors, health, links, Swagger, and generated TypeScript behavior explicit.

## What Changes

- Complete the REST v1 endpoint set for health, CSRF, links, job creation/status/list/history/retry, and Problem Details errors.
- Align canonical routes, OpenAPI schema, generated TypeScript types, and runtime representations.
- Enforce same-origin mutation protection with CSRF/Origin behavior and safe cache/security headers.
- Make health and readiness semantics explicit, bounded, and non-falsely-green.
- Preserve existing B2 behavior and do not add WebSockets, SSE, tokens in JavaScript, or new infrastructure.

## Capabilities

### New Capabilities

- `rest-contracts`: stable REST, security, health, documentation, and generated-client contracts for the MVP application.

### Modified Capabilities

- None.

## Impact

- Affected Django URL/presentation modules, OpenAPI source, generated frontend TypeScript client, contract checks, and frontend API adapters.
- Reuses the accepted B2 job lifecycle and running Compose stack; no POC, telemetry verification, or infrastructure changes are included.
