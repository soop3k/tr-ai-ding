# Implementation Plan — mvp-0a-p0-skeleton

Approved spec revision / G1 record: `openspec/changes/mvp-0a-p0-skeleton/`, approved 2026-12-04 by user text `aprooved`; base SHA `a44394b`.

Existing implementation / reuse: No application implementation exists. Preserve all existing specification, agent framework, `.codex/`, `codex-debug/`, and OpenSpec files.

Architecture and contracts: The A0 deliverable is a safe foundation only. It establishes `backend/`, `frontend/`, and `infrastructure/` roots; Python and Node manifests/locks; `.env.example`; a Compose check service with no published business/infrastructure ports; and root quality commands. A1 owns actual PostgreSQL, Kafka, Django/DRF, health, and proxy services.

Dependency DAG and parallel waves:

1. T1 layout/manifests → T2 environment/ignore rules → T3 Compose/container check → T4 quality runner/docs → T5 integrated verification.
2. T1 and T2 are independent but serialized in the parent workspace because manifests and ignore rules are shared root contracts.
3. T3 depends on T1/T2. T4 depends on T1–T3. T5 depends on all prior tasks.

BDD scenarios (defined before coding):

- `A0-BDD-01`: a clean checkout contains all declared foundation roots and manifests; the scaffold check exits 0.
- `A0-BDD-02`: `.env.example` contains placeholders only, while `.env` is ignored and absent from tracked files.
- `A0-BDD-03`: Compose config parses and declares only the foundation check service; no host ports or Docker socket mounts are present.
- `A0-BDD-04`: the documented root check command passes for the completed scaffold and fails when a required foundation file is temporarily absent.
- `A0-BDD-05`: manifests use pinned versions/lockfiles and do not contain `latest` dependency tags.

Task table:

| ID | OpenSpec task | Agent | Dependencies | File ownership | Acceptance IDs | Tests | Isolation |
|---|---|---|---|---|---|---|---|
| T1 | 1.1 | parent | none | `backend/`, `frontend/`, `infrastructure/`, manifests/locks | A0-R01, A0-R04 | A0-BDD-01, A0-BDD-05 | root workspace; no runtime |
| T2 | 1.2 | parent | none | `.env.example`, `.gitignore` additions | A0-R05 | A0-BDD-02 | root workspace; no secrets |
| T3 | 2.1 | parent | T1/T2 | `compose.yml`, Dockerfiles/build context | A0-R03, A0-R05/A0-R06 | A0-BDD-03 | Compose config only; no `up` required unless available |
| T4 | 2.2–2.3 | parent | T1–T3 | `Makefile`, scripts, A0 docs | A0-R02, A0-R07 | A0-BDD-04 plus shell checks | no host runtime deps |
| T5 | workflow follow-up | parent + independent review | T1–T4 | execution evidence only | A0-R08 | strict validation and full A0 check | clean isolated command run |

Resource limits / shared file locks: Do not start databases, brokers, or Testcontainers in A0. Do not mount `/var/run/docker.sock` into any runtime service. Parent owns root `compose.yml`, manifests, lockfiles, Makefile, and execution records.

PoC and stop conditions: No PoC is claimed by A0. Stop before A1 if dependency lock generation requires compatibility decisions not supported by the approved A0 scope. Do not replace approved technologies or add runtime infrastructure to make A0 checks pass.

QG-1/QG-2/QG-3 applicable checks:

- QG-1 per task: actual diff, scaffold test, formatting/lint where configured, and result report.
- QG-2: strict OpenSpec validation, Compose config parse, manifest/lock checks, documented root check, independent code/security review, and no mandatory A0 check marked NOT_RUN without justification.
- QG-3 is not applicable until all A0–A7 changes are integrated; report stage acceptance as incomplete after this feature.

Integration order / risks: Integrate T1/T2 before Compose because Compose references the declared build context. Keep lockfiles minimal and explicitly provisional until A1/A2 compatibility PoCs. Avoid promising clean startup or migrations in A0; those belong to A1.

G2 approval: PENDING
