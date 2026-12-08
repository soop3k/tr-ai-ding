# Task Context — C2-contract-tests

Change / correction: `mvp-0a-a1-runtime`, post-QG-2 review correction round 2/5.
Agent / role: `python_expert` / `test_generator`.
Objective: Enforce immutable external image references and make runtime BDD evidence non-vacuous.
Base revision: `5c5bbab` plus any disjoint C1 changes only after handoff.
Allowed paths: `scripts/foundation-contract.py`, `tests/foundation/**`, `tests/runtime/**`, `Makefile`.
Required changes: reject mutable external runtime images with a negative fixture; migration-failure fixture must invoke a failing Django migration command while including ingress; add a documented executable `test-bdd` target for the runtime suite.
Forbidden: Compose, backend source, dependency locks, OpenSpec, execution records.
Verification: TDD red/green for new assertions, all foundation suites, `bash tests/runtime/test_runtime.sh`, shell/Python syntax.
Stop: report BLOCKED if the validator cannot distinguish approved local build images from mutable external images without weakening existing checks.
