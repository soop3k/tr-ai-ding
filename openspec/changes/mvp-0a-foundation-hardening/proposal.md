# Proposal

## Why

The archived A0/P0 foundation builds and parses, but QG-2 was invalidated by the updated workflow because the container does not execute the real contract, independent reviews found test and hardening gaps, and prior evidence was incomplete at the integrated revision. The implementation must be recovered without editing the archived change or starting A1.

## What Changes

- Make the Compose `foundation-check` service execute the deterministic foundation contract and fail on missing or forbidden inputs.
- Extend contract coverage to the Dockerfile, copied entrypoint, build context, rendered Compose boundary, and runtime hardening.
- Add a narrow build context that excludes secrets, VCS/debug data, and unrelated repository state; run the check image non-root with read-only/no-new-privilege settings.
- Replace unsupported or vulnerable dependency/image pins with supported compatible versions, regenerate complete locks, and run available integrity/audit checks.
- Reconcile append-only execution evidence at the exact integrated revision and obtain fresh independent code/security reviews plus Docker build/run evidence.

## Capabilities

### New Capabilities

- None.

### Modified Capabilities

- `runtime-foundation`: strengthen the existing foundation contract so the Compose check is real, isolated, reproducible, and security-verifiable.

## Impact

Affected files are limited to the existing foundation Compose/Docker context, shell contract tests/runners, Python and frontend manifests/locks, documentation, and append-only execution evidence. The archived change remains immutable; no A1+ runtime, database, broker, API, worker, UI, or observability behavior is introduced.
