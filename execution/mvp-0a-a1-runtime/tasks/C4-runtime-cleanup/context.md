# Task Context — C4-runtime-cleanup

Correction cycle resumed 2026-12-06 after QG-2 FAIL.

Objective: make the runtime BDD harness guarantee cleanup of both the primary
and migration-failure Compose projects on every exit path.

Base revision: `b15d615`.
Allowed paths: `tests/runtime/test_runtime.sh`, `tests/runtime/README.md`.
Required: preserve the six scenarios, bounded cleanup, failure diagnostics,
and no broad/destructive cleanup. Add a dedicated migration project cleanup
path that runs before the temp directory is removed, including signal/exit
paths. Run shell syntax and the full runtime suite.
Forbidden: production code, Compose, dependency locks, validator, OpenSpec,
execution evidence, unrelated tests. Do not commit.
