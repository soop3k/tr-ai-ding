# Design

## Context

The existing A0 implementation is archived and preserved. Fresh review found that the host contract passes while the Compose entrypoint only prints a readiness message; contract guards can false-positive; Python/npm/image pins and lock integrity need security review; and execution records need exact-revision reconciliation. Docker access is now available for local build/run evidence.

## Goals / Non-Goals

**Goals:**

- Reuse the current host contract and make it runnable inside the check image without Docker socket access.
- Make failure assertions explicit and cover the container files, build context, rendered Compose service, and hardening settings.
- Use authoritative package/image metadata to select supported pins, regenerate locks, and record audit results.
- Produce fresh QG-2 evidence at one integrated revision with independent code and security reviews.

**Non-Goals:**

- No changes to the archived OpenSpec change or its synced main requirements beyond the new approved delta.
- No PostgreSQL, Kafka, Django/DRF runtime, FastStream, CrewAI, UI, proxy, telemetry, deployment, or A1 work.
- No weakening of acceptance criteria when an audit or Docker check is unavailable.

## Decisions

- Use a new delta against `runtime-foundation`; the archived change is immutable history.
- Give `docker_expert`, `test_generator`, `backend_developer`, `frontend_developer`, and `doc_generator` disjoint ownership; parent owns integration/evidence only.
- Keep the check container independent of Docker CLI and the host socket. The host runner may parse Compose, but the image validates only the files copied into its narrow build context.
- Use explicit `if` failure branches instead of relying on `! command` with `set -e`.
- Use the approved digest-pinned Python 3.12 Alpine image (`python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89`) and enforce non-root/read-only/no-new-privilege/no-network or equivalent least privilege in Compose, while preserving the single-service/no-port boundary. No package installation or mutable package upgrade is performed in the image.
- Treat host Compose-policy validation and container snapshot validation as complementary boundaries: both invoke the canonical validator, while only the host has Docker Compose rendering available.
- Cover the `setuptools` build backend explicitly in dependency verification rather than treating it as part of the application requirements lock.
- Treat `.codex/config.toml` as unrelated user state excluded from the candidate revision; preserve `codex-debug/` while adding an ignore rule so session artifacts cannot enter Git or the Docker context.
- Treat unavailable audit or compatibility evidence as BLOCKED and stop QG-2 rather than claiming success.

## Risks / Trade-offs

- [Security updates may alter compatibility] → Verify against authoritative metadata and stop for user approval if the approved foundation contract changes.
- [Running the same contract inside and outside the image can duplicate logic] → Keep one shared contract input set and test both invocation paths; do not introduce a second divergent validator.
- [Docker build context changes can leak files] → Use explicit context allowlists and negative tests for `.env`, keys, `.git`, and `codex-debug`.
- [Audits require network/tool availability] → Record exact command and BLOCKED status; QG-2 cannot pass until mandatory evidence exists.

## Migration Plan

Create and validate this new change on a feature branch. Implement only after G1 and G2 approvals. Run task QG-1, integrate, run Docker build/run and independent reviews at the exact revision, then archive only after a recorded QG-2 PASS. No persistent data or archived history is deleted.
