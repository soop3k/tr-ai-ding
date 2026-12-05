# T3 integration correction report

Status: PASS

## Scope

Corrected the stale A0 Compose service-count contract for approved `mvp-0a-a1-runtime`.
Only the permitted validator and foundation test paths were changed. No Compose,
backend, dependency, OpenSpec, or unrelated execution files were edited.

## Red reproduction

Before the implementation change, the required integration scenario was reproduced
with:

```text
bash tests/foundation/test_foundation_integration.sh
```

Result: exit 1. The real A1 Compose model failed with:

```text
foundation contract failed: compose.yml: expected exactly the foundation-check service
```

The same red run also confirmed the stale regression expectation for the arbitrary
service case. Existing negative checks otherwise remained active.

## Implementation

- `scripts/foundation-contract.py:17-19` now defines the exact approved service
  allowlist: `foundation-check`, `postgres`, `kafka`, `backend`, and `ingress`.
- `scripts/foundation-contract.py:574-575` requires the rendered service-name set
  to equal that allowlist and reports `expected exactly the approved A1 services`.
- The existing `foundation-check` hardening checks remain unchanged and continue to
  run after the allowlist check. Arbitrary services are still rejected.
- `tests/foundation/fixtures/mutate_foundation.py:25-33` now builds valid A1-shaped
  fixtures and retains an explicit arbitrary `outside-scope` mutation.
- `tests/foundation/test_foundation.sh:27-47` and its diagnostic at `:389` were
  updated for the approved service set while retaining all policy mutations.
- `tests/foundation/test_foundation_integration.sh:99` expects the new allowlist
  diagnostic for the arbitrary-service scenario.
- `tests/foundation/test_foundation_container.sh:102-103` verifies all five
  approved rendered services.

## Green verification

All required commands passed with exit code 0:

| Check | Result |
|---|---:|
| `./scripts/check-foundation.sh` | 0 |
| `bash tests/foundation/test_foundation.sh` | 0 — 84 passed, 0 failed |
| `bash tests/foundation/test_foundation_integration.sh` | 0 — 40 passed, 0 failed |
| `bash tests/foundation/test_foundation_container.sh` | 0 — 5/5 smoke scenarios |
| `python3 -m py_compile scripts/foundation-contract.py tests/foundation/fixtures/mutate_foundation.py` | 0 |
| `bash -n scripts/check-foundation.sh tests/foundation/test_foundation.sh tests/foundation/test_foundation_integration.sh tests/foundation/test_foundation_container.sh` | 0 |

The wrapper reported:

```text
foundation contract passed
foundation Compose policy passed
A0 foundation checks passed
```

The Docker suite emitted the existing non-blocking Compose warning that Buildx is
not installed; Docker builds and all five container scenarios completed successfully.

## Concerns

None. Changes are uncommitted as required; parent integration remains responsible
for review and commit handling.
