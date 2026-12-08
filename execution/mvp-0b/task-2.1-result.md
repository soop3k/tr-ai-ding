# Task 2.1 · POC01 outbox recovery

The focused PostgreSQL and Kafka tests passed for process death both before
broker acknowledgement and after acknowledgement but before the publication
mark. They exercise the existing `publish_job_outbox --once` management
command, Django outbox store, and FastStream producer using the B1 fixtures.
The test checkpoints control timing around the real producer and store calls.
The runtime source is unchanged.

## Recovery evidence

- The normal diagnostic acceptance transaction committed the outbox row.
  An independent PostgreSQL connection observed the row as unpublished before
  the first publisher ran and after the publisher claimed it.
- **Before acknowledgement.** The fixture paused Kafka after the producer
  loaded topic metadata. The real producer queued the send with an incomplete
  delivery future. The publication-mark checkpoint stayed unreached while
  Kafka was paused, and PostgreSQL still showed no publication timestamp.
  The publisher was killed before Kafka resumed.
- **After acknowledgement.** Kafka had the original record at offset 0 when
  the publisher reached the checkpoint immediately before marking. PostgreSQL
  still showed no publication timestamp. The publisher was killed there.
- Both publishers exited with signal 9. New clients left the row alone while
  its claim was live. The test moved the abandoned lease into the past, then a
  fresh client successfully published the same row and recorded the timestamp.
  The row had exactly two attempts and no remaining lease. A further restart
  left that state in place.
- Kafka returned the original payload, byte-encoded key, and all stored
  headers, including the trace and correlation headers. The post-ack case
  requires two records. In the pre-ack case Kafka may process the original
  buffered request when it resumes, so either one or two records are valid.

## Commands and results

Run from the repository root.

| Command | Exit | Result |
| --- | ---: | --- |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -vv -s tests/messaging/test_poc01_restart.py` | 0 | 2 passed in 35.07 s on the final test file |
| `task backend:unit` | 0 | 37 passed |
| `task backend:integration` | 0 | 12 passed against real services, including both POC01 cases |
| `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -m 'bdd or contract or architecture'` | 0 | 18 passed |
| `task backend:lint backend:format-check backend:types` | 0 | Ruff clean, 48 files formatted, mypy clean across 32 runtime files |
| `test ! -e tests/poc04/Dockerfile && test ! -e tests/poc04/run.py` | 0 | Both intentional deletions verified |
| `git diff --check` | 0 | No whitespace errors in the tracked diff |

The initial focused run on the inherited test file exited 1 with one pass
and one failure. Stopping and restarting the broker changed the fixture's
ephemeral host port. Using the B1 pause fixture kept the broker on the same
endpoint. The first format check returned exit 201 for one function
signature, which was reformatted before the final run.

For a regression check, a temporary read-only overlay of `outbox.py` added
`no_confirm=True` to the real FastStream publish call. The working tree
source stayed unchanged. The following command exited 1 with exactly one
failure. The `BEFORE_MARK` checkpoint was reached while Kafka was paused.

```sh
docker compose --profile checks run --rm --no-deps -T \
  -v "$mutation_dir/outbox.py:/workspace/backend/messaging/outbox.py:ro" \
  backend-check python -m pytest -q \
  'tests/messaging/test_poc01_restart.py::test_publisher_replays_committed_row_after_process_death[before-ack]'
```

Final focused-run evidence from the application and Kafka assertions.

```text
POC01 phase=before-ack publisher_exit=-9 kafka_records=2 attempts=2 published=true traceparent=00-5ccef045062b1cfe4f3946a275999be1-61e30d0da0d61449-01 message_id=6b5db339-608b-4a9f-b546-31da54298c34
POC01 phase=after-ack publisher_exit=-9 kafka_records=2 attempts=2 published=true traceparent=00-9ac91df550dbcb23164689e28bb69d1c-72cfb45a449141b8-01 message_id=ecd77a45-2a03-4469-b45b-c307338a263b
```

## Tested worktree and environment

Branch `mvp-0a-vertical-slice` at base HEAD
`eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`. The Compose runner mounted
the dirty worktree read-only, including the following files with these SHA-256
fingerprints.

```text
bc2dbcee94d7d66bae83b032607edcf08c441143bbb8b000d074b3f9337c3a49  backend/tests/messaging/test_poc01_restart.py
59927ede8b2ba14bbd20c6e03de96d5dae914f40ecfd3781bc9107d07706a8fb  backend/tests/b1/conftest.py
ccd6410a382bb476586745bd24c6af948a1567da74f192a3f85225ff25cbfc79  backend/messaging/outbox.py
cd5a872477b60afb263620d57dd5e1987dbf91f1b7db8df35e22787a27450f1b  backend/jobs/application.py
0a3435f97f729bb9a7c4c83a351ab8ce9c8ccbd876bb9ca0e994990dcf745a05  backend/jobs/models.py
c28fa29a326687498226bcc290a5e1f6ba612952fc49c03625647b8b03169bbf  backend/jobs/management/commands/publish_job_outbox.py
d75502369f5e30f817469f29e8ac9e7b795dd68fe7efeccf9df3dae025153b7d  backend/requirements/base.txt
41646d9bcfa8d578e5dc251bb684746aa8af0b127f230bee9ad44ab6cef7826f  backend/requirements/dev.txt
```

Docker Engine 29.1.3. Backend runner Python 3.12.16 with Django 5.2.17,
psycopg 3.2.3, FastStream 0.7.9, aiokafka 0.15.0, Testcontainers 4.9.0,
and pytest 9.0.3.

```text
traiding-mvp0-backend-check:latest  sha256:f687fcf5835554b726396f403fe4064b2154ec0fb737e3b30a3c07d171c4ae3c
postgres:16.6-alpine                sha256:1d04b9ba1d4996401f2552b51beda8187f175c0645c091e4781134fc9c9a3eef
confluentinc/cp-kafka:7.6.0         sha256:24cdd3a7fa89d2bed150560ebea81ff1943badfa61e51d66bb541a6b0d7fb047
testcontainers/ryuk:0.8.1           sha256:bf3f74a47dee0acda89aba4b2fc9c7fdcf994a084db02a2d06566f07baae022e
```

The evidence applies to the fingerprinted worktree and the approved
existing-publisher scope. The broader MVP POC matrix names
`python-outbox-core`, which is absent from the existing runtime and check
image. The parent owns any reconciliation of that matrix entry, the OpenSpec
checkbox, independent review, and quality gates.

## Review correction

The first independent review identified that the pre-ack scenario did not
isolate the replay append from the final restart. The test now records the
Kafka end offset after the lease-live restart, asserts that the lease-expiry
restart increases the offset by exactly one, and asserts that a subsequent
restart leaves the offset unchanged. The corrected focused run passed both
cases in 30.85 seconds. The `python-outbox-core` mismatch remains a
REQUIRED_BEFORE_RELEASE blocker for full B1 QG-2 and is not waived here.
Final corrected test fingerprint:
`aa4c13945d6a0435e2582a1cce1522fd01d42e58aeca216bfb2e59c11213630d`.
Final correction verification: `task backend:format-check`, `task
backend:lint`, and focused POC01 tests all exited 0; focused tests reported
2 passed in 30.78 seconds.

## Explicit scope decision

On 2026-12-08 the parent approved the existing custom
`DjangoOutboxStore`/`OutboxPublisherAdapter` as the accepted POC01 mechanism,
instead of integrating `python-outbox-core`. This is an explicit deviation
from the broader POC matrix, limited to the current POC01 verification; the
crash/restart, acknowledgement ordering, header/key, and replay evidence above
remain applicable to the custom implementation.
