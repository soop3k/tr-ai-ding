# Task 3.2 result — POC04 Flow recovery and fencing

## Scope delivered

The production worker now persists the sanitized terminal Flow outcome on each
durable `JobStep`. Public job results remain the existing `{check, checksum}`
contract. Failed and successful retries therefore retain step-level status,
step name, error code, and successful checksum without persisting raw exception
details or secrets.

The existing production claim/finalize transaction remains the recovery
boundary: the job row lock, generation, active message, active execution, and
live lease must all match before a result or terminal event is committed.
Lease reaping terminally interrupts the attempt and its running step; manual
retry creates a new generation and attempt. A late stale attempt is rejected,
and repeated finalization produces one inbox resolution, one terminal event,
and one business result.

The deleted disposable POC04 files remain deleted and were not restored:
`tests/poc04/Dockerfile` and `tests/poc04/run.py`.

## Verification

Base revision at dispatch: `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`

| Command | Result |
|---|---|
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/jobs/test_diagnostic_jobs.py -k flow_step_history` | Exit 0; 1 passed, 23 deselected (after the intentional red run: exit 1 because step result was `None`) |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/jobs/test_diagnostic_jobs.py` | Exit 0; 26 passed in 6.16s |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_poc02_recovery.py tests/messaging/test_adapters.py` | Exit 1; 23 passed, 1 failed in existing POC02 rollback timing checkpoint after 82.82s |
| `docker compose --profile checks run --rm --no-deps -T backend-check ruff check jobs/worker.py tests/jobs/test_diagnostic_jobs.py` | Exit 0; all checks passed |
| `docker compose --profile checks run --rm --no-deps -T backend-check ruff format --check jobs/worker.py tests/jobs/test_diagnostic_jobs.py` | Exit 0 after applying the formatter diff; source mount prevented in-container writes |

The POC02 failure was `test_finalize_rollback_keeps_later_offset_behind_unresolved_record`:
`rolled_back.wait()` timed out before the injected rollback checkpoint. It is
reported as a limitation and was not changed in this task.

## Task fingerprints

Generated after the final edits:

```text
sha256sum backend/jobs/worker.py backend/tests/jobs/test_diagnostic_jobs.py
```

```text
84f2f7f13d79c8529b67d90ce8cca10ddfe063dd0915b90e2fff244f2f721eb9  backend/jobs/worker.py
5ae34d3351b2c714d589611439e2a3617db72bdf505a3fb0462771054a0794b1  backend/tests/jobs/test_diagnostic_jobs.py
```
