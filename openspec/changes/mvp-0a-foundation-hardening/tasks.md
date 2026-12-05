# Tasks

## 1. Container contract and tests

- [x] 1.1 Extend the foundation contract to cover Dockerfile, copied entrypoint, build context, rendered Compose service, explicit failure guards, and negative fixtures; verify host checks fail on each missing/forbidden input and pass on the complete scaffold.
- [x] 1.2 Make the Compose check image execute the shared deterministic contract without Docker socket access; verify the image build and one-shot run pass and a broken fixture exits non-zero.

## 2. Security and reproducibility hardening

- [x] 2.1 Harden Dockerfile/Compose/build context with supported digest-pinned base, non-root runtime, read-only/no-new-privilege/no-network or equivalent least privilege, and secret/VCS/debug exclusions; verify rendered config and image metadata.
- [x] 2.2 Update Python/frontend pins from authoritative metadata, regenerate complete consistent locks, and run applicable integrity/audit commands; verify manifest-lock consistency and record any mandatory command as PASS or BLOCKED.

## 3. Evidence and integration

- [x] 3.1 Update only append-only execution evidence with exact revision, Docker build/run output, audit results, and bounded limitations; verify historical reports and `codex-debug/` remain unchanged.
- [x] 3.2 Run integrated host/container checks, independent code review, independent security review, strict OpenSpec validation, and QG-2; verify no mandatory check is NOT_RUN or BLOCKED before archive.

## Workflow follow-up

- Obtain separate G1 specification approval and G2 detailed-plan approval before implementation.
- Assign implementation to named specialists with disjoint ownership; parent integrates and verifies.
- Archive only after a recorded QG-2 PASS at the exact integrated revision, then request merge approval for the exact commit.
