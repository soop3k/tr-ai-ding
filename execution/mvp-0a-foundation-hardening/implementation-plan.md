# Implementation Plan — mvp-0a-foundation-hardening

Approved spec revision / G1 record: `openspec/changes/mvp-0a-foundation-hardening/`, G1 approved by user text `approve` on 2026-12-04; base SHA `8b31ff6` (`8b31ff67dda48bab01e56380ed1e65447bca6660`).

Existing implementation / reuse: Preserve the archived `2026-12-04-mvp-0a-p0-skeleton` change, `openspec/specs/runtime-foundation/spec.md`, all existing A0 implementation files, historical reports, approvals, and untracked `codex-debug/`. Reuse the current host runner, Compose service name, manifests, and npm lock structure. The approved base is the digest-pinned Python 3.12 Alpine image `python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89`; no package installation or mutable package upgrade is permitted. Exclude unrelated dirty `.codex/config.toml` from the candidate revision, and ignore/preserve `codex-debug/`. Do not start A1+.

Architecture and contracts:

- `scripts/foundation-contract.py --root <path>` is the single offline, read-only validator for scaffold files, lock/direct-pin consistency, required container inputs, and explicit failure diagnostics. It uses only Python standard library and returns nonzero on any failure.
- `scripts/check-foundation.sh` invokes the validator against the checkout and performs host-only rendered Compose policy checks. The container entrypoint invokes the same validator against its baked snapshot; it does not need Docker CLI, network, or Docker socket access.
- `tests/foundation/test_foundation.sh` owns component/contract checks and explicit negative fixtures. `tests/foundation/test_foundation_container.sh` owns Docker integration fixtures and runtime metadata checks. Test fixtures never mutate the checkout.
- `docker_expert` owns Compose, `.dockerignore`, Dockerfile, and image entrypoint. The entrypoint may copy/invoke `scripts/foundation-contract.py`, but the validator remains owned by `test_generator`.
- `backend_developer` and `frontend_developer` own independent dependency updates and lock regeneration. They must return tool versions, authoritative metadata, exact commands, and audit results.

Global constraints:

- Scope is A0/P0 hardening only. No PostgreSQL, Kafka, Django/DRF runtime, FastStream, CrewAI, UI, proxy, telemetry, deployment, push, or merge.
- No changes to the archived prior change in place.
- Host target is Python 3.12 and Node 22 as declared by the existing manifests; current host Python 3.14 is not a substitute for Python 3.12 lock verification.
- The Compose file contains exactly `foundation-check`, no published ports, no mounts, and no Docker socket.
- The image uses the approved digest-pinned Python 3.12 Alpine base, numeric non-root user, read-only root filesystem, `no-new-privileges`, `cap_drop: [ALL]`, and `network_mode: none` or an equivalent explicitly evidenced restriction.
- Secrets, VCS metadata, debug artifacts, and unrelated files must not enter the build context.
- Mandatory unavailable Docker, registry, Python, Node, audit, or reviewer evidence yields BLOCKED; no waiver or “PASS WITH LIMITATIONS”.

Dependency DAG and waves:

1. Preflight and G2 approval: verify roles, exact base, Docker access, registries, Python 3.12/Node 22 tooling, and G1 hashes.
2. Wave 1 after G2: H01 validator/tests; H02 Docker/Compose; H03 Python locks; H04 frontend lock. H01 and H02 agree on validator CLI/input inventory before implementation; H03/H04 are disjoint.
3. Wave 2: H05 docs after entrypoints/locks stabilize; H06 independent host/BDD fixture suite; H07 independent Docker/container smoke suite. Serialize Docker builds using unique image/project names.
4. Wave 3: parent integrates and verifies QG-1; independent `code_reviewer`, `security_auditor`, and `software_architect` review the exact integrated SHA; parent resolves findings through delegated corrections.
5. QG-2: run all mandatory checks at one SHA, append evidence, and stop unless verdict is PASS.

BDD scenarios before coding:

- FH-01 clean scaffold: host and Compose entrypoints execute the same validator and pass.
- FH-02 missing inputs: isolated fixtures missing Dockerfile, entrypoint, manifest, lock, `.env.example`, or scaffold file exit nonzero with the artifact named.
- FH-03 forbidden Compose policy: fixtures with extra service, published port, socket mount, writable root, missing no-new-privilege, or capability relaxation exit nonzero; comments containing `ports:` do not fail.
- FH-04 context exclusion: synthetic `.env`, private key, `.git`, `codex-debug`, and unrelated files are absent from the effective context/export.
- FH-05 container failure: a successfully built broken fixture reaches the real entrypoint, exits nonzero, and emits the missing/invalid artifact diagnostic.
- FH-06 lock drift: Python direct pin/hash/include drift and npm root/integrity drift fail deterministically; consistent locks pass.
- FH-07 hardening metadata: rendered Compose and image/container inspection show one service, no ports/mounts/socket, non-root, read-only, no-new-privilege, no capabilities, and no network.

Task table:

| ID | OpenSpec | Owner | Exclusive write paths | Dependencies | Acceptance | QG-1 evidence |
|---|---|---|---|---|---|---|
| H01 | 1.1 | `test_generator` | `scripts/foundation-contract.py`, `scripts/check-foundation.sh`, `tests/foundation/test_foundation.sh` | G2; interface agreement with H02 | FH-01/02/03/06 | red-green tests, shell/Python syntax, result report |
| H02 | 1.2, 2.1 | `docker_expert` | `compose.yml`, `.dockerignore`, `infrastructure/foundation/**` | G2; H01 validator contract | FH-01/03/04/05/07 | build/run, config JSON, image metadata, context evidence |
| H03 | 2.2 | `backend_developer` | `backend/pyproject.toml`, `backend/requirements/**`, `backend/README.md` | G2; Python 3.12/registry | FH-06 | pip-tools, require-hashes, pip check, pip-audit |
| H04 | 2.2 | `frontend_developer` | `frontend/package.json`, `frontend/package-lock.json`, `frontend/README.md` | G2; Node 22/registry | FH-06 | npm ci, npm ls, npm audit, lock diff |
| H05 | 3.1 | `doc_generator` | `README.md`, `infrastructure/README.md` | H01–H04 handoffs | FH-01/07 | documented commands execute as written |
| H06 | 1.1, 3.2 | independent `test_generator` | `tests/foundation/test_foundation_integration.sh`, `tests/foundation/fixtures/**` | H01–H04 | FH-01/02/03/04/06 | independent host/BDD results |
| H07 | 1.2, 3.2 | `e2e_tester` | `tests/foundation/test_foundation_container.sh` | H01–H05; Docker | FH-04/05/07 | real build/run and broken-image results |
| H08 | 3.2 | parent + independent reviewers | no implementation paths; reports only | H01–H07 integrated | all/FH-01–07 | exact-SHA QG-2 evidence |

Required commands and expected evidence:

- Preflight: `openspec --version`, `openspec list --json`, `openspec status --change mvp-0a-foundation-hardening --json`, `docker info`, `docker compose version`, `python3.12 --version`, `node --version`, package/audit tool versions.
- Host: `bash -n scripts/check-foundation.sh`, `python3.12 -m py_compile scripts/foundation-contract.py`, `bash tests/foundation/test_foundation.sh`, `bash tests/foundation/test_foundation_integration.sh`, `docker compose --env-file .env.example config --format json`, explicit `setuptools==84.2.1` build-backend audit/lock verification, and `git diff --check` on the candidate file set excluding unrelated `.codex/config.toml`.
- Docker: `docker compose build foundation-check`, `docker compose run --rm -T foundation-check`, `docker image inspect` for user/entrypoint/base digest, and `bash tests/foundation/test_foundation_container.sh` with unique fixture tags/projects.
- Dependencies: Python 3.12 isolated `pip-compile --generate-hashes`, `pip install --require-hashes`, `pip check`, `pip-audit`; Node 22 `npm install --package-lock-only`, `npm ci --engine-strict --ignore-scripts`, `npm ls --all`, `npm audit --include=dev`.
- OpenSpec: `openspec validate mvp-0a-foundation-hardening --type change --strict --no-interactive`; after QG-2 PASS only, archive and validate archived/main specs again.

Stop conditions and risks:

- Any unsupported dependency replacement, failed audit, incompatible Python/Node tooling, Docker build/run failure, missing specialist, or material review finding stops the affected lane and records FAIL/BLOCKED. No parent workaround or scope weakening.
- Direct lock comparison cannot prove arbitrary Python transitive closure offline; require package-manager hash-enforced installs and audits for that claim.
- Docker context tests must use harmless canaries and never include secrets. Do not use the Docker socket in the image.

QG-1/QG-2:

- QG-1 requires named owner, base/candidate revision, exact owned-path diff, acceptance mapping, actual command outputs, and no ownership violation for each task.
- QG-2 requires all QG-1 PASS, independent integration/BDD and Docker tests, security/code/architecture reviews on the exact SHA, clean lock/audit evidence, Docker build/run, strict OpenSpec validation, and archived-change preservation. Any mandatory missing evidence is BLOCKED; any executed failure/material finding is FAIL.

G2 approval: APPROVED by user reconciliation (`approve` / `easiest` / `first`), 2026-12-05; final artifact hashes recorded in approvals.md.
