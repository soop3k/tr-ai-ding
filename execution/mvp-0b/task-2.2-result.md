# Task 2.2 · POC02 FastStream consumer recovery

**POC02 PASS on the corrected worktree.** This result covers task 2.2. B1 gates remain with the parent.

## Initial verification before the authorized correction

**POC02 FAIL · Task BLOCKED at that revision**

The tests register the production FastStream handler and run the real job worker and Flow against disposable B1 PostgreSQL and Kafka containers. The harness injects timing at Flow, finalization and acknowledgement boundaries and reads actual Kafka group offsets. This initial run used the inherited runtime source.

## Findings

- Three partition deliveries progressed independently. While the synchronous Flow kickoff on partition 0 was held in its worker thread, partitions 1 and 2 reached a durable result and committed. Group offsets were `(-1, 1, 1)` before release and `(1, 1, 1)` after it.
- Restart between database commit and Kafka acknowledgement replayed the record. The replacement subscriber committed offset 1 and PostgreSQL retained one attempt, one completed inbox row and one completion event. This case restarts the FastStream subscriber and its Kafka group clients in the test process.
- The real Flow timeout handler produced `FLOW_STEP_TIMEOUT`. The failed step and attempt, retried inbox row and next command were visible in PostgreSQL before the original delivery committed. The retry completed with one completion event.
- A terminal-event insert failure rolled back the inbox, result, attempt and step finalization together. FastStream fetched the next record without acknowledging or replaying the failed offset first. Once the second record finished, Kafka committed offset 2 despite offset 0 receiving no acknowledgement. The test checkpoint let maintenance resolve the first job before the second record finished so its original Kafka resolution can be measured independently of lingering lease state.
- During group reassignment, the replacement FastStream subscriber attempted to acknowledge partition 2 offset 0 while the original worker was still active. `JobWorker.claim` classifies a `RUNNING` job as ignored and writes that inbox outcome. The adapter then acknowledges the delivery because it cannot distinguish an active claim from a resolved duplicate. Safe handling needs an atomic distinction in `backend/jobs/worker.py`, outside the assigned write scope, plus consumer handling that prevents offset advancement on an unresolved record.

The test publishes persisted command bodies through FastStream with explicit partition selection. Publication crash recovery belongs to POC01. This report covers task 2.2 only. The parent owns any expansion of runtime write scope and all quality gates.

## Commands and results

Run from the repository root.

| Command | Exit | Result |
| --- | ---: | --- |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -vv -s tests/messaging/test_poc02_recovery.py` | 1 | Initial five-case run, 3 passed and 2 failed in 65.57 s |
| `task backend:unit` | 0 | 37 passed, 29 deselected |
| `git diff --check` | 0 | Tracked diff passed |
| `test ! -e tests/poc04/Dockerfile && test ! -e tests/poc04/run.py` | 0 | Both paths remain absent |

Initial failures were `test_finalize_rollback_keeps_later_offset_behind_unresolved_record` (group offset was -1 when the following record started) and `test_rebalance_and_manual_recovery_fence_late_result` (the expected wait for an acknowledgement attempt did not time out). The final tests record the durable state after each fault before asserting the original boundary.

## Tested environment

Branch `mvp-0a-vertical-slice` at base HEAD `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2` with the dirty runtime mounted read-only. Docker Engine 29.1.3, Python 3.12.16, FastStream 0.7.9, aiokafka 0.15.0, Django 5.2.17, psycopg 3.2.3, CrewAI 1.15.50, Testcontainers 4.9.0 and pytest 9.0.3.

```text
traiding-mvp0-backend-check:latest  sha256:f687fcf5835554b726396f403fe4064b2154ec0fb737e3b30a3c07d171c4ae3c
postgres:16.6-alpine                sha256:1d04b9ba1d4996401f2552b51beda8187f175c0645c091e4781134fc9c9a3eef
confluentinc/cp-kafka:7.6.0         sha256:24cdd3a7fa89d2bed150560ebea81ff1943badfa61e51d66bb541a6b0d7fb047
testcontainers/ryuk:0.8.1           sha256:bf3f74a47dee0acda89aba4b2fc9c7fdcf994a084db02a2d06566f07baae022e
```

```text
96c4ae22b54cb9df31ff259633ebeeacf471c4f4d57c753bc1bc7a5d7a2063b1  backend/tests/messaging/test_poc02_recovery.py
59927ede8b2ba14bbd20c6e03de96d5dae914f40ecfd3781bc9107d07706a8fb  backend/tests/b1/conftest.py
e7fd231b76340e98a38ee499dc905542497ca7408ad4e1065b876299ccaa88cd  backend/messaging/consumer.py
36dbe1c6e52caef2725f5f569fc86308ad0ec1f371f7541e637fed772845f86f  backend/messaging/worker_app.py
c4d9ddf07e8ecd73276d3b29633e25e67fd7066e4597f7f9168c867bb91f4597  backend/jobs/worker.py
cd5a872477b60afb263620d57dd5e1987dbf91f1b7db8df35e22787a27450f1b  backend/jobs/application.py
83e71ef231cf27ffc1e7b25907a8d40dfe5a639d3a03e016353f6f09c8c14e1e  backend/jobs/maintenance.py
67cd7a1a8b3bc2a25099712e831fa6df493cf5862fbcee539c688bfd1c10efba  backend/diagnostics/flow.py
d75502369f5e30f817469f29e8ac9e7b795dd68fe7efeccf9df3dae025153b7d  backend/requirements/base.txt
41646d9bcfa8d578e5dc251bb684746aa8af0b127f230bee9ad44ab6cef7826f  backend/requirements/dev.txt
```

## Initial evidence rerun

The focused pytest command above exited 1 on the fingerprinted tests, with
3 passed and 2 failed in 65.68 s. Ruff lint and format passed in the
`task backend:lint backend:format-check backend:types` run. The mypy command
was still running when status was requested.

The rebalance case continued into manual recovery before asserting the
original acknowledgement violation. Running the production lease reaper
and manual retry created a new generation. The replacement delivery
completed and committed offset 2. Releasing the old worker preserved the
job, both attempts, both steps and terminal events exactly. The early
acknowledgement attempt and premature `IGNORED` row still fail the test.
In this run the broker offset query immediately after the acknowledgement
attempt returned -1.

```text
POC02 rollback offset before later record=-1 final=2
POC02 restart message_id=c9619363-0ae6-4fda-b6ef-bcd9fb15fa75 offset=-1->1 attempts=1
POC02 timeout message_id=a5b9ab1c-1dc6-4cbf-b03a-da13f3cb78a8 retry=abcaada2-44c0-403e-ae80-56639e31f4a7 offset=2
POC02 rebalance live_inbox=IGNORED live_offset=-1 final_offset=2 old=30fb6fa1-c7f7-4209-8f86-21b6777232d3 recovered=cb83b5bb-929d-41ac-ab25-8e8901b5df80 late_result_preserved_snapshot=true
```

## Authorized correction

The worker now distinguishes an unresolved current claim from a resolved delivery while holding the job row lock. An unresolved claim leaves the inbox untouched. A fenced finalization also defers acknowledgement. Duplicate and stale records acknowledge only after the worker returns a durable resolution. The consumer uses FastStream's manual negative acknowledgement to rewind an unresolved or failed delivery before fetching again, with a 250 ms async delay to bound retry frequency. If the partition was revoked, its new owner resumes from the broker's committed position. Malformed commands retain their existing acknowledgement path.

### Regression runs before the patch

| Command | Exit | Result |
| --- | ---: | --- |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_adapters.py -k 'same_running_command or expired_claim or durable_resolution'` | 1 | 2 failed, 2 passed, 9 deselected in 4.94 s. Both unresolved deliveries attempted acknowledgement. The completed duplicate and the stale command passed their durable-inbox checks. |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_poc02_recovery.py -k 'rebalance or rollback'` | 1 | 2 failed, 3 deselected in 27.29 s. Reproduced premature acknowledgement on reassignment and advancement past the rolled-back record. |

The initial unit harness used Django's default test transaction and hit a SQLite table lock across worker threads. The integration-style unit cases now use committed test rows via `django_db(transaction=True)`. The first patch check also failed with a `TypeError` on the FastStream injection alias in an instance check. The correction uses FastStream's concrete `KafkaAckableMessage` for the retry path and retains the injection annotation on the registered handler.

### Verification after the correction

| Command | Exit | Result |
| --- | ---: | --- |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -vv -s tests/messaging/test_poc02_recovery.py` | 0 | 5 passed in 89.28 s |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q -m unit tests/messaging` | 0 | 14 passed, 7 deselected in 7.40 s |
| `task backend:unit` | 0 | 40 passed, 29 deselected in 9.23 s |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q -m architecture tests/architecture` | 0 | 3 passed in 2.89 s |

Following rollback, Kafka reported offset 1 before the second record was
processed and offset 2 after it completed. After reassignment there was no
acknowledgement attempt for the live delivery, its inbox row was absent, and
its committed offset was -1. After the lease reaper durably resolved the
original delivery, Kafka committed offset 1 before the manual retry was
published. The retry reached offset 2, and the old worker's late result left
the job, attempts, steps, and terminal events unchanged.

```text
POC02 concurrent offsets=(-1,1,1) while partition 0 Flow blocked; final=(1,1,1)
POC02 rollback offset before later record=1 final=2
POC02 restart message_id=d348a0b8-8db8-4189-8bd9-a0d72af4ddc0 offset=-1->1 attempts=1
POC02 timeout message_id=f4dcfde4-0cdc-402c-b34a-5b6f752b01c9 retry=8e217789-a0e7-4be1-9fdf-b818c9baa2e0 offset=2
POC02 rebalance live_inbox=None live_offset=-1 final_offset=2 old=3663489c-c41c-469d-9f62-2086faac4e9e recovered=efc5d077-1404-4e77-82f7-1d34874a2879 late_result_preserved_snapshot=true
```

Files changed relative to the initial evidence on the same base HEAD and
working branch.

```text
5a17a81d190f46f0aa3a1b7176df92ce61ff107f6096ab32ee4e6e2adbf49399  backend/jobs/worker.py
9682cd83ee3bdb9d306ef2e0b6c370f1984bc3754f6b63f6f7aecab75654ebcf  backend/messaging/consumer.py
c2be551e605bb25ae9a5d547be0cca38465826568e0a612dba2b68a3722a82f9  backend/tests/messaging/test_adapters.py
3e2189f2200a3d35b39776ffce45d74a30450e50c51068719747e0dbd5181fc8  backend/tests/messaging/test_poc02_recovery.py
```

The first strict type check on this runtime exited 1 because aiokafka 0.15.0
does not ship a `py.typed` marker. The final change adds an
`import-untyped` suppression on that single exception import. The consumer
fingerprint after this type-only change is
`aae7a37861c8bfa4c15eff740a4d250b3c7f1e36c8bca3f6692a95446cae9247`.
The other correction fingerprints above still apply.

`git diff --check` exited 0. The POC01 test retained SHA-256
`aa4c13945d6a0435e2582a1cce1522fd01d42e58aeca216bfb2e59c11213630d`,
and both intentionally deleted POC04 files remained absent.

Final combined run on those fingerprints exited 0 with 22 passed in
69.17 s, including all five real-service POC02 cases.

```sh
docker compose --profile checks run --rm --no-deps -T backend-check \
  python -m pytest -vv -s -m 'unit or integration or architecture' \
  tests/messaging/test_poc02_recovery.py tests/messaging/test_adapters.py \
  tests/messaging/test_publisher_command.py tests/architecture
```

Final `task backend:lint backend:format-check backend:types` exited 0.
Ruff lint passed, all 49 files were formatted, and mypy found no issues in
32 source files.

## Follow-up correction · runtime lease reaping and three-partition barrier

The Django command `python manage.py reap_expired_leases` runs one sweep.
The default Compose stack runs `python manage.py reap_expired_leases --watch`
in `jobs-maintenance` once the backend is healthy. This dedicated process
sweeps every five seconds and uses the existing transactional fencing and
interruption logic. An operator still initiates a manual retry.

The focused unit regression uses Django's command registry and checks the
attempt's `RUNNING → INTERRUPTED` transition before the retry endpoint
creates a new generation. The rebalance case runs the deployed watch
command as a subprocess against the test PostgreSQL database. It checks
the durable interruption, cleared lease, original inbox resolution, and
interruption event before requesting retry. The rollback case now uses the
one-shot command.

The concurrency case holds all three Flow kickoffs in worker threads until
the test observes entry into all three. While every kickoff is held, the
event loop queries Kafka and PostgreSQL. All three group offsets are
`(-1,-1,-1)` and the inbox rows are absent. After release the offsets reach
`(1,1,1)`, and each command has one completed attempt and durable result.

| Command | Exit | Result |
| --- | ---: | --- |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/jobs/test_diagnostic_jobs.py -k reap_expired_leases_command` (before runtime change) | 1 | 1 failed, 22 deselected in 0.73 s. Django reported `Unknown command: 'reap_expired_leases'`. |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_poc02_recovery.py -k 'rebalance or three_partitions'` (before runtime change) | 1 | 1 failed, 1 passed, 3 deselected in 38.57 s. The reaper command was unavailable and the rebalance case timed out waiting for interruption. |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -vv -s tests/messaging/test_poc02_recovery.py` | 0 | 5 passed in 65.80 s on the final fingerprints. First green run passed in 63.36 s. |
| `task backend:unit` | 0 | 40 passed, 29 deselected in 5.90 s. |
| `task backend:lint backend:format-check backend:types` | 0 | Ruff lint passed, 50 files formatted, mypy found no issues in 33 source files. |
| `docker compose --profile '*' config --quiet` | 0 | All profiles render. Both `jobs-worker` and `jobs-maintenance` appear in the default configuration. |
| `docker compose --profile checks run --rm --no-deps -T backend-check python manage.py reap_expired_leases --help` | 0 | Django discovers the command and exposes `--watch`. |
| Isolated Compose `build jobs-maintenance`, `up -d --wait --wait-timeout 60 jobs-maintenance`, and `exec -T backend python manage.py shell` smoke | 0 | Two separate sweeps transitioned expired attempts to `INTERRUPTED` with `LEASE_EXPIRED` before manual retry returned them to `PENDING` in a new generation. An unexpired attempt stayed `RUNNING`. The isolated stack used a temporary image tag and tmpfs PostgreSQL storage. |
| `git diff --check` | 0 | Tracked diff passed. |

The POC01 test retained SHA-256
`aa4c13945d6a0435e2582a1cce1522fd01d42e58aeca216bfb2e59c11213630d`.
The intentionally deleted POC04 Dockerfile and runner remain absent.

Working branch `mvp-0a-vertical-slice` at base HEAD
`eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`. The isolated Compose smoke
runtime image was `traiding-backend:task22-lease-reaper` at
`sha256:d77e6c05f777894181aa333cffbea12f1c9f4ca24559023b08ce4e0ad83afb31`.
Final correction fingerprints follow. The worker, consumer, and
maintenance transaction retain the previously recorded fingerprints.

```text
3c7c8880e7f7d8a18f2440b3828ce0fc139fd1bd4e1bd9b228cc630fa11442ba  compose.yml
f7be6b744b896533921dc487ed09d69a9f1cca25996eaa529cbeb8f2381fa7b3  backend/jobs/management/commands/reap_expired_leases.py
0e3d68aced9b45ad57dda162a7e4e70419c35fb2c658b6559c2111ce13f11b6d  backend/tests/messaging/test_poc02_recovery.py
2d5c0b96795a1280440dd5836b434ce8c2172a07de99f39a5eedcf2cfb2d23b0  backend/tests/jobs/test_diagnostic_jobs.py
```
