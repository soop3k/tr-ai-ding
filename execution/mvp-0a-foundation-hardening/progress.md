# Progress — mvp-0a-foundation-hardening

Current phase / active branch / base SHA: QG-2 PASS / `mvp-0a-foundation-hardening` / `8b31ff6`
G1 spec approval reference: APPROVED by user text `approve`, 2026-12-04
G2 plan approval reference: APPROVED by user text `approve`, 2026-12-04
Merge approval reference: NOT_STARTED

| Task/package | Owner | Dependencies | State | Revision | Corrections (0–5) | Evidence |
|---|---|---|---|---|---|---|
| Foundation hardening | named specialists, parent integration | G1 + reconciled G2 approved | PASS at QG-2 | `c69669c` | 5 | `openspec/changes/mvp-0a-foundation-hardening/`, `implementation-plan.md`, results/ |

Blockers / independent approved work:

- Archived A0/P0 change and implementation are preserved; no A1+ work is authorized.
- Docker access is restored: build and run both pass for the current readiness-only image.
- Previous QG-2 verdict is invalid under updated rules; fresh code/security reviews remain CHANGES_REQUIRED until remediation.

Next action / pending user decision: Archive the completed OpenSpec change; merge approval remains separate and has not been requested.

Quality gate results / actual commands:

- `docker info` → PASS
- `docker compose build foundation-check` → PASS
- `docker compose run --rm foundation-check` → PASS, but readiness-only behavior remains a reviewed gap
- archived OpenSpec validation → PASS
- current QG-2 verdict → BLOCKED before this new change
- new change strict OpenSpec validation → PASS
- detailed implementation plan and task contexts prepared; plan SHA `7fe5664c09758d22d1d7dceb62ec40ec38a17f83d17f91b648fe6f84495748fa`

## Append-only implementation evidence — 2026-12-04

- H01 contract/test specialist: host contract and negative fixtures PASS; `45 foundation tests passed, 0 failed`; Python 3.12.16 compile and shell syntax PASS.
- H02 Docker specialist plus parent verification: digest-pinned Python 3.12 Alpine image, non-root `10001:10001`, read-only root, `no-new-privileges`, `cap_drop: ALL`, `network_mode: none`, no ports/mounts; build and one-shot run PASS.
- H03 backend specialist: hash-verified Python locks regenerated; require-hashes install, `pip check`, and strict `pip-audit --disable-pip` for base/dev PASS with zero reported vulnerabilities.
- H04 frontend specialist: npm lock regenerated with SHA-512 integrity; `npm ci`, `npm ls`, TypeScript/Vite checks, and npm audit PASS with zero reported vulnerabilities. A parent rerun was network-blocked by DNS (`EAI_AGAIN`) and does not replace the specialist evidence.
- H05 documentation specialist: assigned README changes and validation PASS.
- H06 independent integration: `bash tests/foundation/test_foundation_integration.sh` PASS, `37 foundation integration scenarios passed, 0 failed` with Docker access; mutation run correctly failed on `.env` canary.
- H07 independent container suite: `bash tests/foundation/test_foundation_container.sh` PASS, `4/4` scenarios, including clean run, context exclusions, broken lockfile rejection, and runtime isolation.
- Parent checks: `python3.12 -m py_compile scripts/foundation-contract.py`, shell syntax checks, host contract, host wrapper, strict OpenSpec validation, Docker build/run all PASS. The repository-wide `git diff --check` finding remains limited to pre-existing `.codex/config.toml` whitespace and is excluded from this change.
- Independent final code/security review: pending; QG-2 remains pending until both reports are returned for the exact integrated diff.

## Append-only correction evidence — 2026-12-04

- Code review correction 1 found and resolved: missing npm `scheduler`, Python extras, Compose entrypoint/command overrides, and broad `.dockerignore` acceptance. Contract increased to 54 tests.
- Security correction 2 found and resolved in the working tree: missing Python transitive lock records (`asgiref`/`pluggy`) are now rejected; Trivy scan of the dynamically upgraded image reported 0 CVEs.
- Code/security correction 3 found remaining blockers: npm semver and optional platform records, Compose `build.target`, and dynamic `apk upgrade` reproducibility. Contract specialist implemented the npm/Compose checks and reported 69 contract tests, 37 integration scenarios, and 5 container smoke scenarios passing.
- Current QG-2 verdict: **BLOCKED**. The Docker specialist could not yet produce a reproducible zero-CVE image without dynamic package upgrades; current Dockerfile still contains `apk upgrade --no-cache`. Do not archive or request merge approval until this is replaced, the final image is rebuilt/scanned, and fresh independent reviews PASS on the exact final diff.
- Correction 4: the contract specialist added npm peer-range validation, host validation of Dockerfile/entrypoint content, and `pid: host` rejection. Parent verification: `76 foundation tests passed, 0 failed`, `37 foundation integration scenarios passed, 0 failed`, `5/5` container smoke scenarios, and OpenSpec strict PASS.
- Current QG-2 verdict remains **BLOCKED**: independent security review still finds that exact APK pins are fetched from a mutable Alpine mirror, and no supported immutable snapshot or vendored/checksummed package source was verified within this MVP. No archive, commit-as-complete, merge approval, or PASS claim is permitted until that evidence exists and fresh final reviews pass.

OpenSpec status / archive / commit references: new change active, not archived; base `8b31ff6`.

## Append-only advisor evidence — 2026-12-05

- `workflow_manager` read-only resume review: **BLOCKED**. Explicit approval is required before remediation. Decisions required: Chainguard versus Alpine, host/container contract parity, build-dependency lock/audit coverage, `.codex/config.toml` scope, `codex-debug/` handling, and exact candidate revision/review procedure.
- `software_architect` read-only resume review: **BLOCKED**. Approved artifact hashes still match, but the implementation is only in the working tree and differs from the approved plan on image base and contract boundary; `setuptools==84.2.1` is outside the audited lock set; `.codex/config.toml` and unignored `codex-debug/` require explicit scope decisions. No archive, apply, merge approval, or A1+ work is authorized.

## Append-only reconciliation approval — 2026-12-05

- User replied `approve`, then selected `easiest`. Parent interpreted this as approval of the least-disruptive package recorded in `approvals.md`: retain Chainguard, document complementary host/container boundaries, add `setuptools` coverage, exclude `.codex/config.toml`, ignore/preserve `codex-debug/`, and produce an exact candidate revision for fresh reviews.
- Planning artifacts were reconciled without changing archived history. Implementation remediation is now authorized only within the revised scope; QG-2 remains BLOCKED until exact-revision evidence and fresh independent reviews pass.

## Append-only remediation evidence — 2026-12-05

- Backend specialist added `backend/requirements/build.in` and hash-verified `build.txt` for `setuptools==84.2.1`; Python 3.12 require-hashes installs, `pip check`, and strict `pip-audit` passed for build/base/dev locks.
- Validator specialist added build-backend consistency checks and six negative/positive scenarios; `82 foundation tests passed, 0 failed`, integration `37 foundation integration scenarios passed, 0 failed`.
- Docker specialist copied the build locks into the snapshot and allowlisted them; clean image build/run passed with Chainguard digest, UID `10001:10001`, read-only root, no-new-privileges, all capabilities dropped, and network none.
- Documentation specialist corrected the Chainguard description and added `/codex-debug/` ignore protection; debug artifacts remain preserved local state and outside the candidate/Docker context.
- E2E specialist updated the broken-image fixture for the new build locks; `bash tests/foundation/test_foundation_container.sh` passed `5/5` scenarios.
- Parent integrated verification: Python/shell syntax, host contract, host integration, container suite, host Compose checks, Docker build/run, strict OpenSpec validation, and candidate-scoped diff checks all passed. Candidate revision is pending exact staging/commit and independent reviews.

## Append-only exact-revision review evidence — 2026-12-05

- Candidate revision reviewed: `4970f48ae450e04c8a935f0582105c0474c538c4`; reviewers excluded unrelated `.codex/config.toml` and `execution/mvp-0/stage-a/**`.
- `code_reviewer`: **CHANGES_REQUIRED**. Found build-lock pair optional in the validator; approval hashes and exact-revision execution evidence stale.
- `security_auditor`: **BLOCKED**. Found the pinned Chainguard image reports Python `3.15.2`, incompatible with the declared Python `>=3.12,<3.13` target; also confirmed the optional build-lock and stale evidence blockers.
- `software_architect`: **CHANGES_REQUIRED**. Confirmed canonical validator reuse and host/container boundary coherence, but reproduced acceptance of a snapshot with both build locks removed and found stale exact-revision/hash evidence.
- QG-2 remains **BLOCKED**. Recovery: require build locks unconditionally, select and verify a Python 3.12 image digest, reconcile replacement artifact hashes and exact-SHA evidence, then rerun the full independent review cycle.

## Append-only correction evidence — 2026-12-05

- User selected the first recovery option: digest-pinned `python:3.12-alpine@sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89`, with no package installation or mutable upgrade.
- Docker specialist verified Python `3.12.16`, numeric user `10001:10001`, approved base digest, Docker build/run, host checks, and isolation.
- Validator specialist enforced the exact base digest and Python 3.12 runtime, and made both build locks mandatory. Parent verification: `84 foundation tests passed, 0 failed`, `40 foundation integration scenarios passed, 0 failed`, and container suite `5/5`.
- Parent reran Python/shell syntax, host/integration/container tests, Compose config, no-cache Docker build/run, runtime version, strict OpenSpec validation, and candidate-scoped diff checks; all passed. A new exact candidate commit is pending before fresh independent reviews.

## Append-only final evidence reconciliation — 2026-12-05

- Exact candidate implementation revision: `66ef6df83850f0038f19ac4583aa4d228a194a4c`.
- Exact candidate checks: Python compile and shell syntax PASS; host contract `84/84`; host integration `40/40`; container suite `5/5`; Compose config PASS; no-cache Docker build/run PASS; runtime `Python 3.12.16`; strict OpenSpec validation PASS; candidate-scoped `git diff --check` PASS.
- Exact dependency checks: temporary Python 3.12 environments installed `build.txt`, `base.txt`, and `dev.txt` with `--require-hashes`; `pip check` PASS for all three; `pip-tools 7.4.1`; `pip-audit 2.10.1` strict audits PASS with no known vulnerabilities for all three environments. Frontend npm CI/ls/audit evidence remains PASS from exact-candidate review.
- Exact-candidate independent reviews: `code_reviewer`, `security_auditor`, and `software_architect` all inspected `66ef6df` and found no implementation defect; their BLOCKED verdicts were solely due to the evidence records being stale at review time. Reports are preserved under `execution/mvp-0a-foundation-hardening/results/` and require a final confirmation pass after this evidence commit.

## QG-2 final verdict — 2026-12-05

- Verified implementation revision: `c69669ccb0587302b3e32687e696abbbc38de114` (base `8b31ff67dda48bab01e56380ed1e65447bca6660`). The evidence-only commit contains no production implementation changes; QG-2 evaluates the exact integrated candidate revision above.
- Final independent reviewers: `code_reviewer` PASS, `security_auditor` PASS, `software_architect` PASS. Reports: `results/final-reviews-c69669c.md`.
- Mandatory checks: host 84/84, integration 40/40, container 5/5, Docker build/run and isolation PASS, Python 3.12.16 and exact digest PASS, hash-enforced Python locks/pip check/pip-audit PASS, npm CI/tree/audit PASS, strict OpenSpec validation PASS, candidate-scoped diff check PASS.
- QG-2 verdict: **PASS**. No mandatory check is NOT_RUN or BLOCKED. Archived change and main specs remain unchanged pending archive action.

## Append-only resume evidence — 2026-12-05

- Updated-workflow preflight: `openspec --version` → 2.3.0; active change listed and status `in-progress`; Python 3.12.16; Node 22.22.1; Docker Compose 2.40.3; `docker info` exit 0.
- Current working-tree verification (base `8b31ff6`, no integrated candidate commit): `python3.12 -m py_compile scripts/foundation-contract.py` PASS; shell syntax checks PASS; `bash tests/foundation/test_foundation.sh` PASS (`76 foundation tests passed, 0 failed`); `bash tests/foundation/test_foundation_integration.sh` PASS (`37 foundation integration scenarios passed, 0 failed`); `bash tests/foundation/test_foundation_container.sh` PASS (`5/5`); Compose config PASS; `docker compose build foundation-check` PASS; `docker compose run --rm -T foundation-check` PASS; strict OpenSpec validation PASS.
- `git diff --check` remains non-clean only because the unrelated dirty `.codex/config.toml` has trailing whitespace on lines 1–2. This was not changed or normalized during resume.
- Fresh independent `code_reviewer` report: **BLOCKED**. Required exact-revision evidence is missing; implementation/documentation disagree with the approved plan on Alpine versus Chainguard; `.codex/config.toml` is out of approved scope.
- Fresh independent `security_auditor` report: **CHANGES_REQUIRED**. Findings: repository-controlled approval policy in `.codex/config.toml`; `setuptools==84.2.1` build dependency is outside the hash-locked/audited dependency set; stale progress claims do not describe the current Chainguard implementation; untracked `codex-debug/` contains raw session logs and is not Git-ignored.
- Fresh independent `software_architect` report: **BLOCKED**. Findings: host runs rendered Compose policy checks while the container runs snapshot validation only; implementation uses Chainguard while the plan says Alpine; no exact integrated revision exists; `.codex/config.toml` is out of scope.
- Resume QG-2 verdict: **BLOCKED**. Mandatory independent reviews returned material findings and the exact integrated revision/evidence is absent. Preserve the active change and implementation; do not archive, request merge approval, or advance to A1+. Recovery requires user-approved reconciliation of the plan/spec versus image choice and scope, remediation of dependency/policy/debug-artifact findings, then a fresh exact-revision review cycle.
