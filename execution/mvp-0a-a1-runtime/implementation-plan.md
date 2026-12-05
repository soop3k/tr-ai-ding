# Implementation Plan — mvp-0a-a1-runtime

Approved spec revision / G1 record: `openspec/changes/mvp-0a-a1-runtime/`; user `approve`, 2026-12-05; base SHA `a6465c0`.

Existing implementation / reuse: Preserve the A0 foundation Compose service, digest-pinning rules, `.env.example`, validator, Docker hardening, lock structure, and all existing foundation tests. Do not modify unrelated `.codex/config.toml` or the two pre-existing untracked stage-A reports.

Architecture and contracts:

- Add a backend composition root with Django settings, `manage.py`, ASGI/URL configuration, and internal liveness/readiness endpoints.
- The internal probe paths are fixed for this package as `/health/live` and `/health/ready`. Readiness is migration-gated: database connectivity and successful migrations are required; Kafka health is reported separately and does not make the API database readiness falsely green.
- Add PostgreSQL and Kafka as internal Compose services with named volumes and explicit health checks. Add backend and a minimal protected-ingress skeleton without exposing internal service ports.
- Keep runtime dependencies pinned and hash-locked. Do not add Outbox, FastStream, CrewAI, worker, UI, full telemetry, or business endpoints in this change.
- Runtime services use the existing non-root/read-only/no-new-privilege conventions where compatible with database image behavior; document any image-specific exception and verify it.

Dependency DAG and parallel waves:

1. T1 backend bootstrap and readiness source files; T2 dependency locks/container inputs may run in parallel only while they have disjoint ownership.
2. T2 must finish before T3 because Compose references its image context and lockfiles.
3. T1 and T2 feed T3 Compose/runtime integration.
4. T4 independent runtime/BDD/container verification depends on T1–T3 and owns test fixtures only.
5. T5 parent integration/evidence/QG-1 aggregation depends on all prior tasks; no production changes.

BDD scenarios (defined before coding):

- `A1-BDD-01`: rendered Compose contains PostgreSQL, Kafka, backend, ingress, named volumes, internal networks, and only protected ingress host ports.
- `A1-BDD-02`: clean isolated startup reaches database/broker/backend health and backend readiness after migrations.
- `A1-BDD-03`: a deliberately failing migration leaves backend readiness unavailable and dependent services not ready.
- `A1-BDD-04`: restart without volume removal preserves database and broker state.
- `A1-BDD-05`: direct host connections to database, Kafka, backend internal, OTLP, and metrics ports are impossible because they are not published.
- `A1-BDD-06`: missing/mutable runtime image or dependency lock input fails the existing contract validation.

Task table:

| ID | OpenSpec task | Agent | Dependencies | File ownership | Acceptance IDs | Tests | Isolation |
|---|---|---|---|---|---|---|---|
| T1 | 1.1 | backend_developer | none | `backend/config/**`, `backend/manage.py`, backend bootstrap tests only | runtime-substrate readiness/migration requirements | Django unit/contract checks, migration-failure fixture | no Compose edits; no dependency manifest edits |
| T2 | 1.2 | python_expert + docker_expert | none | backend dependency lock additions, backend Dockerfile, runtime build context | reproducible-dependency requirement | hash-enforced install, image contract, Python checks | serialized with T3; no backend source edits |
| T3 | 1.3 | docker_expert | T1, T2 | `compose.yml`, `infrastructure/postgres/**`, `infrastructure/kafka/**`, `infrastructure/nginx/**`, runtime env additions | startup, persistence, isolation, ingress requirements | Compose render, container startup/health, port policy | exclusive Compose ownership |
| T4 | 2.1 | test_generator + e2e_tester | T1–T3 | runtime integration fixtures/tests and BDD glue only | A1-BDD-01..06 | isolated Docker Compose startup/restart/migration-failure/port checks | no production edits |
| T5 | 2.2 | parent | T4 | `execution/mvp-0a-a1-runtime/**` evidence only | exact revision/QG evidence | strict OpenSpec, diff ownership, QG-1 aggregation | parent-only |

Resource limits / shared file locks:

- Serialize edits to `compose.yml`, `.env.example`, dependency manifests/locks, and shared Docker context.
- Use unique Compose project names, volume names, networks, and temporary fixture directories per test run.
- Do not run full application startup concurrently with other Docker-heavy checks.
- Never mount the Docker socket into runtime services; Testcontainers/Compose control is test-runner-only.

PoC and stop conditions:

- This change must establish only the substrate; POC01/02/03/04 remain separate gates.
- Stop if the selected database/Kafka/backend images cannot satisfy the approved isolation/readiness contract, if lock generation/audit fails, or if Docker build/run is unavailable.
- Stop and request user direction if a dependency requires replacing an approved technology or adding Outbox/FastStream/CrewAI early.
- At most five correction iterations; unresolved mandatory failures are BLOCKED.

Required verification command families:

- Preserve and run `./scripts/check-foundation.sh`, `bash tests/foundation/test_foundation.sh`, `bash tests/foundation/test_foundation_integration.sh`, and `bash tests/foundation/test_foundation_container.sh`.
- Render with `docker compose --env-file .env.example --profile '*' config --format json` and assert only ingress has host ports.
- Run isolated `docker compose -p <unique-project> up -d --build`, `ps`, sanitized service logs, `/health/live`, and `/health/ready` probes.
- Run the committed migration-failure fixture and verify a non-ready backend plus blocked ingress routing.
- Restart without `down -v` and verify a database marker, broker state, named volumes, and backend readiness survive.
- Record Docker image/container IDs, exit codes, sanitized logs, and exact integrated revision. Static Compose output never substitutes for Docker build/runtime evidence.

QG-1/QG-2/QG-3 applicable checks:

- QG-1 per task: exact owned-path diff, contract/unit checks, applicable lint/type checks, result report, and no ownership violation.
- QG-2: all T1–T4 QG-1 PASS; isolated Compose startup/restart/migration-failure checks; internal-port policy; dependency audit; strict OpenSpec validation; independent code/security/runtime review on the exact integrated revision. No mandatory NOT_RUN.
- QG-3: not applicable to this package; full MVP-0 remains incomplete.

Integration order / risks:

1. Integrate T1 backend source.
2. Integrate T2 dependency/container inputs after checking no overlap.
3. Integrate T3 Compose/infrastructure and run the complete runtime smoke suite.
4. Integrate T4 tests/evidence and run QG-1 checks at the exact candidate revision.
5. Parent records QG-2 only after independent reviews; archive only after QG-2 PASS.

G2 approval: APPROVED — user text `approve g2`, 2026-12-05
