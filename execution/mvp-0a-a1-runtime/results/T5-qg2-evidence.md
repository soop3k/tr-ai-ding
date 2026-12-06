# T5 parent QG-2 evidence

Status: assembled; final independent review aggregation pending after resumed correction cycle.

Exact integrated implementation revision: `6b9b8a16c8e057bf8663c7982d7f29c0cc9b63ae`  
Evidence/review revision: `31830c44669a1c22f8fbcada522e2dfc09ce09d1`  
Base revision: `a6465c0`

## Mandatory commands and results

- `./scripts/check-foundation.sh` — exit 0; foundation contract, Compose policy,
  and A0 checks passed.
- `bash tests/foundation/test_foundation.sh` — exit 0; `84 foundation tests
  passed, 0 failed`.
- `bash tests/foundation/test_foundation_integration.sh` — exit 0; `41 foundation
  integration scenarios passed, 0 failed`.
- `bash tests/foundation/test_foundation_container.sh` — exit 0; `Container
  smoke scenarios passed: 5/5. Cleanup exit: 0. Suite exit: 0.`
- `timeout 720s bash tests/runtime/test_runtime.sh` — exit 0; `Runtime BDD
  scenarios passed: 6/6`.
- Python 3.12 Alpine locked dev verification with explicit test SQLite — exit 0;
  `7 passed`, `All checks passed!`, `System check identified no issues`.
- `openspec validate mvp-0a-a1-runtime --type change --strict --no-interactive`
  — exit 0; change valid.
- `git diff --check` — exit 0.

## Runtime image evidence

- `traiding-backend:0.1.0`: `sha256:da384b04ee8de8e4240ade5c220130b541b93bf5936d62a7357bf5950ff304b0`, Linux/amd64, user `10001:10001`.
- `traiding-foundation:0.1.0`: `sha256:75ac1d7092515f356bdd1a336cc8755820e0106de6ac14a1e29db6c0d9b5865d`, Linux/amd64, user `10001:10001`.
- External runtime images are referenced by immutable digests in `compose.yml`.
- The container suite verified read-only root, no-new-privileges, all capabilities dropped, no network, and no mounts for the foundation image.
- Runtime BDD cleanup removed the unique Compose containers, networks, and labeled volumes; no persistent test resources remain.

## Review status

- Code: PASS.
- Architecture: PASS on implementation; evidence binding reconciled here.
- Security: PASS.
- Runtime/E2E: pending serial cleanup recheck; the first concurrent review run
  observed resources belonging to overlapping test activity.

Auth/TLS and public secret management remain explicitly deferred by approved
A1 scope; this package is not a public deployment claim. Final QG-2 review is
required before archive, merge, or any MVP completion claim.
