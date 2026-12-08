# Task 3.1 result

**DONE** for the authorized SEC-03 correction. The focused suites and all
three PoC suites passed on the final working tree. Parent verification and
OpenSpec acceptance are pending.

## Initial checkpoint

**BLOCKED** at the requested checkpoint before the publisher correction. Base revision
`eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2` on
`mvp-0a-vertical-slice`, with working-tree changes. Parent verification and
OpenSpec task acceptance are pending.

## Implementation and blocker

- `backend/telemetry/database.py` traces Django queries under an existing
  recording span and omits SQL, parameter values, and database exception text.
- `backend/telemetry/span_logs.py` and `backend/telemetry/runtime.py` emit
  allowlisted JSON events with trace and span IDs for Docker log collection.
  The OTLP exporter continues to run through the SDK batch processor.
- `compose.yml` enables Promtail environment expansion and makes the collector
  config available to the isolated checks. `monitoring/loki/config.yml` sets
  the seven-day ingestion limit explicitly alongside retention and query lookback.
- `backend/tests/b1/poc03_job.py` and
  `backend/tests/b1/test_poc03_observability.py` exercise real HTTP with CSRF,
  PostgreSQL, the runtime publisher and FastStream worker, CrewAI, and the
  Jaeger and Loki APIs. Promtail reads the disposable diagnostic container's
  Docker JSON log. Jaeger restart re-resolves its ephemeral host port.
- The publisher forwards the persisted W3C headers to Kafka, but its own
  `outbox.publish` span starts as a root in
  `backend/messaging/outbox.py:97`. In an outage run the publisher used trace
  `86598ef448275077bec1ac068732ea77`, while the REST/worker/Flow used
  `6c34ad1cc66d4118b6211122c2c0f398`. The publisher is outside this task
  assignment's write paths. The test requires the publish span and its log
  in the persisted REST trace. Parent handoff is to restore the saved W3C
  context when starting the publish span and preserve the forwarded headers.
  The POC04 harness deletions still show `AD` in Git status.

## Evidence at the checkpoint

Use `docker compose --profile checks run --rm --no-deps -T backend-check`
as the prefix for the Python commands below.

| Command | Result |
| --- | --- |
| `python -m pytest -q -s tests/b1/test_poc03_observability.py -k rest_to_flow` before runtime edits | Exit 1. Jaeger returned REST, consumer, worker, and Flow spans. The DB span assertion failed. A separate SDK probe failed exit 1 with no structured Flow log. |
| `python -m pytest -q -s tests/b1/test_poc03_observability.py -k compactor` | Exit 0, 1 passed in 113.12s. The real Loki sweeper reduced two stored chunks to one. The 167h sample remained queryable and the 169h sample was removed. The isolated probe allowed historical input, accelerated compaction/sweeping, and retained the 168h threshold. |
| `python -m pytest -q -s tests/b1/test_poc03_observability.py` on the earlier harness | Exit 1 overall. The Loki seven-day boundary test passed (167h queryable, 169h push returned HTTP 400). |
| `python -m pytest -q -s tests/b1/test_poc03_observability.py -k 'rest_to_flow or exporter_unavailable'` after runtime edits | Exit 1, 2 failed on harness assertions. Jaeger reached the Loki correlation assertion. The outage job reached COMPLETED at committed Kafka offset 1 and emitted a real OTLP timeout. The Promtail fixture used bridge networking because Testcontainers replaced its kwargs. The fixture and timeout assertion were corrected. |
| `python -m pytest -q -s --tb=short tests/b1/test_poc03_observability.py` | Already running at checkpoint, session 50460. Jaeger trace `d688cfacda2449acea0c9b94f3c4e24a` was queryable and then expired with the shortened 8s TTL. Full exit, correlation after the Promtail fix, Jaeger restart, and final dual-exporter assertions were pending. |
| `python -m pip check` | No broken requirements. |
| `python -m pytest -q -m unit tests` | 40 passed, 34 deselected in 7.69s. |
| `task backend:lint`, `task backend:format-check`, `task backend:types`, `task docker:config` | Exit 0 for each. Ruff checked 54 formatted files and mypy checked 35 source files. |
| `docker compose run --rm --no-deps -T loki -config.file=/etc/loki/config.yml -verify-config=true` | Config valid. |
| `docker compose run --rm --no-deps -T promtail -config.file=/etc/promtail/config.yml -config.expand-env=true -check-syntax` | Exit 0. No syntax issues. |
| `git diff --check` and `git diff --cached --check` | Exit 0. Untracked Python was covered by Ruff. |

Resolved Compose configuration has Badger with `BADGER_EPHEMERAL=false`,
`BADGER_SPAN_STORE_TTL=168h`, and the named `jaeger_data` volume mounted at
`/badger`. The 8s TTL probe verifies query expiry through the same pinned
Badger implementation. It does not measure a seven-day elapsed interval. The
Compose syntax invocations initialized the previously absent Loki and Promtail
named volumes. No deletion was performed.

Docker Engine 29.1.3, Compose 2.40.3+ds1-0ubuntu1. Check image ID
`sha256:f687fcf5835554b726396f403fe4064b2154ec0fb737e3b30a3c07d171c4ae3c`.
Service images are Jaeger 1.62.0, Loki and Promtail 3.3.2, PostgreSQL 16.6-alpine
at the checked-in digests, and B1 Kafka 7.6.0 with digest
`sha256:24cdd3a7fa89d2bed150560ebea81ff1943badfa61e51d66bb541a6b0d7fb047`.
Installed versions include OTel SDK and OTLP HTTP exporter 1.46.1,
Django 5.2.17, FastStream 0.7.9, aiokafka 0.15.0, psycopg 3.2.3,
CrewAI 1.15.50, and Testcontainers 4.9.0. Lock SHA-256 values are
`d75502369f5e30f817469f29e8ac9e7b795dd68fe7efeccf9df3dae025153b7d`
for `base.txt` and
`41646d9bcfa8d578e5dc251bb684746aa8af0b127f230bee9ad44ab6cef7826f`
for `dev.txt`.

## Publisher correction

The parent authorized changes to `backend/messaging/outbox.py` and publisher
telemetry tests. The adapter now passes the existing W3C extractor's context to
`start_as_current_span`. Empty extracted context falls back to the ambient
context. The adapter preserves its Kafka span attributes, headers, key, and
acknowledgement and publication-marking sequence.

The SDK regression in `backend/tests/messaging/test_adapters.py` uses the real
OpenTelemetry tracer and an in-memory exporter to inspect the span. It asserts
the saved trace ID and remote parent span ID, retention of the ambient span
for an invalid header, the Kafka span attributes, and header forwarding.
The real-service POC03 test in `backend/tests/b1/test_poc03_observability.py`
also requires the publish span to be a child of the REST span and its Loki log
to match the Jaeger span ID.

Using the check-runner prefix above:

- `python -m pytest -q tests/messaging/test_adapters.py -k publisher_span_uses_saved_w3c_context`
  exited 1 before the fix (1 failed, 1 passed, 13 deselected). The valid-header
  case used the unrelated ambient trace ID. The same command exited 0 after
  the fix (2 passed, 13 deselected in 1.08s).
- `python -m pytest -q tests/messaging/test_adapters.py` exited 0
  (15 passed in 5.37s).
- `task backend:lint backend:format-check docker:config` exited 0 after
  formatting the added test. Ruff reported 54 formatted files.
- `task backend:types` exited 0 with no issues in 35 source files.
- `python -m pytest -q --tb=short tests/messaging/test_poc01_restart.py tests/messaging/test_poc02_recovery.py`
  exited 0 (7 passed in 172.11s).
- The POC03 correlation scenario passed with trace
  `e4385f9bd2f84cbc818aa6430c622e13`. The Jaeger span IDs matched Loki logs
  for REST `f4b3fd0165061578`, publisher `a15a75b7d9cdde7d`, consumer
  `b645cea337061788`, worker `9700ded236e34972`, and Flow
  `83e36a635dfbd364`. Jaeger returned the same span IDs after restart.
  PostgreSQL held one terminal effect and Kafka committed offset 1.
- With both exporter destinations paused, trace
  `5777cbb26b134a67af926f70d4c397f8` produced actual OTLP and Promtail timeout
  evidence, while PostgreSQL held the completed job and Kafka committed
  offset 1.
- `python -m pytest -q -s --tb=short tests/b1/test_poc03_observability.py`
  exited 0 (5 passed in 275.18s). The run covered the restart and trace/log
  checks, both exporter failures, Badger query expiry at the shortened 8s TTL
  (trace `04317cadb272f2579d05b878cffb9bd7`), and the Loki seven-day cutoff.
  Loki accepted and returned the 167h sample, rejected a 169h push with
  HTTP 400, and swept the 169h chunk in the separate backfill probe.
- The pre-correction full run exited 1 (3 passed, 2 failed in 270.59s).
  It hit the missing publisher span and a Loki query timeout after the
  chunk count fell from two to one. The compactor query uses a 172h range
  and passed on the corrected full run without an assertion change.
- `git diff --check` and `git diff --cached --check` exited 0. Both intentional
  POC04 deletions still show `AD` in Git status.

SHA-256 of the publisher correction inputs and tests:

```text
8835b2b41f64354ced1e46ca288a98631275f3cc4c55bff5d2ad0e3376365100  backend/messaging/outbox.py
363d0f84aa3df21cfe0fcd29e8a903fd9d3ecab98ebde5127c9c902e9fd832e3  backend/tests/messaging/test_adapters.py
66041317eaab944f164332a0bb9ff92210101f4367381d3442f51996f42433e7  backend/tests/b1/test_poc03_observability.py
```

## Publisher span security correction

The regression invokes the adapter with a broker exception containing a
synthetic private marker. Before the fix the exported SDK span included
that marker and the test failed. The adapter now disables automatic exception
events and exception-derived status text for the publish span. It marks a
failed send with the generic OTel `ERROR` status and rethrows the same
exception. The regression checks the serialized span, empty event list, and
lack of a status description, and verifies that the outbox is still unmarked.

- `docker compose --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_adapters.py -k publisher_exports_safe_error` before the fix exited 1 (1 failed, 15 deselected in 0.99s). The synthetic marker was present in the exported span.
- `docker compose --env-file .env.example --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_adapters.py -k publisher_exports_safe_error` after the fix exited 0 (1 passed, 15 deselected in 0.80s).
- `docker compose --env-file .env.example --profile checks run --rm --no-deps -T backend-check python -m pytest -q tests/messaging/test_adapters.py` exited 0 (16 passed in 5.17s).
- SHA-256 of `backend/tests/messaging/test_adapters.py` for the focused and
  adapter suites is `da14b0ac85a0c54ee6efdb8fbce9d74ff620c73b7a9296c00e38cd846604c11f`.
- `task backend:lint backend:format-check docker:config` exited 0, with 54 Python files already formatted.
- `task backend:types` exited 0 with no issues in 35 source files.
- `git diff --check` and `git diff --cached --check` exited 0. The intentional POC04 deletions still show `AD`.
- In the post-correction POC03 run, Jaeger and Loki matched trace
  `a87f2e8e341a447a8f5e166bc5f56c31` at REST span `cc40741a55d1b35a`,
  publish span `a210decfc909f550`, consumer span `f8145e59e953f072`,
  worker span `f2a4faed305ba383`, and Flow span `dd5dff7e51a70c6f`.
  The same spans were returned after the Jaeger restart, and Kafka
  committed offset 1. The isolated 8s TTL probe expired trace
  `ebbcc44d81820341e6ef5117a396d62d`.
- With Jaeger and Loki paused, trace `2b2e9b5778d042dbac806a4feb9dce86`
  verified that the job still completed and Kafka committed offset 1.
- `docker compose -p traiding-mvp0 --env-file .env.example --profile checks run --rm --no-deps -T backend-check python -m pytest -q -s --tb=short tests/b1/test_poc03_observability.py`
  exited 0 (5 passed in 235.51s). Loki accepted and returned the 167h sample,
  rejected a 169h push with HTTP 400, and swept the 169h chunk in the separate
  backfill probe.

### Full POC03 input fingerprints

The command resolves Compose explicitly with the repository's sample environment
and project `traiding-mvp0`. The set below contains raw SHA-256 file hashes
of the application packages, migration inputs, locks and check-image recipe,
pytest configuration and fixture code, and Compose and collector configs. The
resolved `backend-check` service hash is SHA-256 of compact key-sorted JSON from
`docker compose -p traiding-mvp0 --env-file .env.example --profile checks config --format json | jq -cS '.services["backend-check"]'`.
The final seven entries give the local image IDs, tags, and repository digests
from Docker. Containers generate disposable IDs, fixture values, and ephemeral
ports during the invocation.
Before-and-after fingerprint checks matched all 57 entries for the run at
base revision `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`.

```text
fa66013ff7933f9347b3405f64d4226ae9ed67b91eafec609d918b279e80dc0e  .env.example
4dc0af8acd26650c4b8652e29b8a9e9b39510fcde0701ca5f587be6579b6cb82  backend/Dockerfile.check
9e745870300bd8ef9f8577187d4e82be6512905b720986383c537657044ff275  backend/config/__init__.py
b54d510d0819a4a7d4b8d1f04fb93df4d5bbf5afd30ce0a6f1c7ab91ff79022d  backend/config/asgi.py
2a07a5c6081e7bd1c54504c306ab3e24dc36c5ddc8f607f097488fc89ea06a92  backend/config/health.py
70855cc161f8f697776672067ab7c37d1303235cca230afb1ecee72108887753  backend/config/settings.py
b100c93bc12c8c920c6a5063656a5ac830dddeaa4c4362b3222eb2b8c82e1815  backend/config/urls.py
eb7f8735b681c167c367035512691ea8a41bf6986db9fc43c28c51f3841ecac4  backend/config/wsgi.py
cbe091b5375da92cc10b25c22a0e1843558d0cb3d29ce5a730c31f01b637a653  backend/diagnostics/__init__.py
67cd7a1a8b3bc2a25099712e831fa6df493cf5862fbcee539c688bfd1c10efba  backend/diagnostics/flow.py
aea99fb614a38f47e260edb0c700874e2de2f5e473cf61969065dfe2e4b3a788  backend/docs/openapi.yaml
01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b  backend/jobs/__init__.py
cd5a872477b60afb263620d57dd5e1987dbf91f1b7db8df35e22787a27450f1b  backend/jobs/application.py
cdccdd9a8004ce1fb7692f9d6cc17621e683b8a03b1da136137a91ff5f3dfa0e  backend/jobs/apps.py
83e71ef231cf27ffc1e7b25907a8d40dfe5a639d3a03e016353f6f09c8c14e1e  backend/jobs/maintenance.py
01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b  backend/jobs/management/__init__.py
01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b  backend/jobs/management/commands/__init__.py
c28fa29a326687498226bcc290a5e1f6ba612952fc49c03625647b8b03169bbf  backend/jobs/management/commands/publish_job_outbox.py
f7be6b744b896533921dc487ed09d69a9f1cca25996eaa529cbeb8f2381fa7b3  backend/jobs/management/commands/reap_expired_leases.py
fcbd4309a89b68aa78da92f20e636b0d9cbc02af7a75bed29a9744c5c5f9ba28  backend/jobs/management/commands/run_job_worker.py
651a2f6f83ba239e7d14d754f374bf9d0177f17f2d79948f30842dbb4d23df48  backend/jobs/migrations/0001_initial.py
d5622d1e3533599b7853b1903425062e9109c014291ff47a7cedefcf72c77d0f  backend/jobs/migrations/0002_rename_messaging_i_processed_3d70c8_idx_messaging_i_process_b850ee_idx_and_more.py
a3f33a6e6cf16bdf4a1ed827216a017a5082c0bde84b8b8bd15a3e9913a70327  backend/jobs/migrations/0003_retryrequest.py
cef864eff107c008279d3714b858e2605393074cfb4de2aa1047dcec59902926  backend/jobs/migrations/0004_jobstep.py
01ba4719c80b6fe911b091a7c05124b64eeece964e09c058ef8f9805daca546b  backend/jobs/migrations/__init__.py
0a3435f97f729bb9a7c4c83a351ab8ce9c8ccbd876bb9ca0e994990dcf745a05  backend/jobs/models.py
f0af1d4d47abf1bd3950eece40622c0abfd8c066f39ec8284d2b3a22acab2ac3  backend/jobs/presentation.py
5a17a81d190f46f0aa3a1b7176df92ce61ff107f6096ab32ee4e6e2adbf49399  backend/jobs/worker.py
eb4ab20c0190b0247d9230f908c1c35aa6a4ec87243c7c75c4fdc933d382c355  backend/manage.py
091c8e8b5c4529d52844e4b3e6d015155bba977fe80a8afd2a86050bc2d145bf  backend/messaging/__init__.py
aae7a37861c8bfa4c15eff740a4d250b3c7f1e36c8bca3f6692a95446cae9247  backend/messaging/consumer.py
89983f95ffabfeac76ca8efb237c6420d58a9d81e9b17fe428eaed88d42074dc  backend/messaging/outbox.py
36dbe1c6e52caef2725f5f569fc86308ad0ec1f371f7541e637fed772845f86f  backend/messaging/worker_app.py
960767bd199b665682e2712e653037366cbbba8f33b2b13bcb2b0cd540eea8a4  backend/pyproject.toml
d75502369f5e30f817469f29e8ac9e7b795dd68fe7efeccf9df3dae025153b7d  backend/requirements/base.txt
41646d9bcfa8d578e5dc251bb684746aa8af0b127f230bee9ad44ab6cef7826f  backend/requirements/dev.txt
49abaef8fdcede78d610723b097cd41bdec4891d2fdeec8d067c3c744986cd7b  backend/telemetry/__init__.py
88eef0e3dba5556506746af6f89c226b440a3108baddac083f57a3f486ad76a7  backend/telemetry/database.py
1f4f583a5420c813ee616149be3260342ff37e5c4593d0359917a65bc0dcd39a  backend/telemetry/middleware.py
657a94aff1f7a4e2366486baad5964412eb718eb2550221111027d7875c16659  backend/telemetry/propagation.py
6ce7296e7a7b2c6e7bec76f5dc735099e7a16e0d9059bf8de6e2107e73c17ce5  backend/telemetry/runtime.py
cc841300a248cae00b399eb693df18e89be229e8182c98141b8a74b6d561e31b  backend/telemetry/span_logs.py
5bd454d93a90b3caf3f013aabd9ca402ffa8ed83e6480bdeb0995854e7f4315b  backend/tests/__init__.py
59927ede8b2ba14bbd20c6e03de96d5dae914f40ecfd3781bc9107d07706a8fb  backend/tests/b1/conftest.py
b1709383a85f8501f30d033a1dadfb25b432dea6b8f929a5950016b062b24a29  backend/tests/b1/poc03_job.py
66041317eaab944f164332a0bb9ff92210101f4367381d3442f51996f42433e7  backend/tests/b1/test_poc03_observability.py
fae9834f223d3c13a70a26de5acbd99532d39112557ddaab1e2ee2a0df404063  compose.yml
2ec6badadd31ca1f35adcdcc7b75d2fb954676b74f2c932cc70ea7ece8489bd1  monitoring/loki/config.yml
edf70e87867f79682fc0edce97db5a205c26cb74c2c566bdd4a6250c4a69abf2  monitoring/promtail/config.yml
40620b0eea1011b3777f66cc6b2705f6004ff553674832b537958816402b8385  resolved-backend-check-compose-json
sha256:f687fcf5835554b726396f403fe4064b2154ec0fb737e3b30a3c07d171c4ae3c ["traiding-mvp0-backend-check:latest"] ["traiding-mvp0-backend-check@sha256:f687fcf5835554b726396f403fe4064b2154ec0fb737e3b30a3c07d171c4ae3c"]
sha256:836e9b69c88afbedf7683ea7162e179de63b1f981662e83f5ebb68badadc710f ["jaegertracing/all-in-one:1.62.0"] ["jaegertracing/all-in-one@sha256:836e9b69c88afbedf7683ea7162e179de63b1f981662e83f5ebb68badadc710f"]
sha256:8af2de1abbdd7aa92b27c9bcc96f0f4140c9096b507c77921ffddf1c6ad6c48f ["grafana/loki:3.3.2"] ["grafana/loki@sha256:8af2de1abbdd7aa92b27c9bcc96f0f4140c9096b507c77921ffddf1c6ad6c48f"]
sha256:cb4990801ec58975c5e231057c2bcf204c85fac428eec65ad66e0016c64b9608 ["grafana/promtail:3.3.2"] ["grafana/promtail@sha256:cb4990801ec58975c5e231057c2bcf204c85fac428eec65ad66e0016c64b9608"]
sha256:1d04b9ba1d4996401f2552b51beda8187f175c0645c091e4781134fc9c9a3eef ["postgres:16.6-alpine"] ["postgres@sha256:1d04b9ba1d4996401f2552b51beda8187f175c0645c091e4781134fc9c9a3eef"]
sha256:24cdd3a7fa89d2bed150560ebea81ff1943badfa61e51d66bb541a6b0d7fb047 ["confluentinc/cp-kafka:7.6.0"] ["confluentinc/cp-kafka@sha256:24cdd3a7fa89d2bed150560ebea81ff1943badfa61e51d66bb541a6b0d7fb047"]
sha256:bf3f74a47dee0acda89aba4b2fc9c7fdcf994a084db02a2d06566f07baae022e ["testcontainers/ryuk:0.8.1"] ["testcontainers/ryuk@sha256:bf3f74a47dee0acda89aba4b2fc9c7fdcf994a084db02a2d06566f07baae022e"]
```

## SECURITY-01 and SECURITY-02

The adapter records `OUTBOX_PUBLISH_FAILED` and releases the failed row for
retry. The CLI reports that code through Django's failed command exit for
both single-run and polling modes. The adapter still raises the original
failure to its caller. The database, worker, and consumer spans emit generic
`ERROR` status for raised operation failures. Claim and finalization
exceptions still follow the consumer's existing retry path without an ACK.

Verification used the working tree at base revision
`eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`. Commands in the table that start
with `python` ran with this prefix:

```sh
docker compose -p traiding-mvp0 --env-file .env.example --profile checks run --rm --no-deps -T backend-check
```

| Command | Result |
| --- | --- |
| `python -m pytest -q --tb=short tests/messaging/test_adapters.py tests/messaging/test_publisher_command.py tests/telemetry/test_propagation.py -k safe_error` before runtime edits | Exit 1, 6 failed, 2 passed, 17 deselected in 4.00s. The markers escaped to the outbox row, CLI boundary, and claim/finalization spans. The query span left a non-Django execute failure at `UNSET`. |
| `python -m pytest -q --tb=short tests/messaging/test_adapters.py tests/messaging/test_publisher_command.py tests/telemetry/test_propagation.py` after runtime edits | Exit 0, 25 passed in 5.91s, including saved W3C parent and invalid-header fallback. |
| `python - < /tmp/traiding-sec-3.1-EbHYiq.py` | Exit 0. A disposable process using the publisher command and PostgreSQL exited 1, kept the row unpublished, and stored only the error code. Promtail sent three Docker log lines to Loki, including the sanitized CLI error. The private marker was absent from the queried logs. A real PostgreSQL driver failure during finalization rolled back without an ACK. Jaeger trace `93000b9aa6504e05a09d4a7b577da7b1` contained 19 spans and showed generic error status on the failed database, worker, and consumer spans. The full trace contained no private driver marker. |
| `task backend:lint backend:format-check backend:types docker:config` during parallel integration runs | Ruff lint and format passed, with 54 Python files formatted. The mypy container exited 137 and interrupted this combined command before Compose verification. |
| `task backend:types` run separately | Exit 0, no issues in 35 source files. |
| `task docker:config` | Exit 0. |
| `python -m pytest -q -s --tb=short tests/b1/test_poc03_observability.py` during parallel integration runs | Exit 1, 4 passed in 346.79s. Docker timed out restarting Jaeger after the correlation assertions. The dual-exporter outage still completed at Kafka offset 1. Both retention checks and the Loki compactor check passed. |
| `python -m pytest -q -s --tb=short tests/b1/test_poc03_observability.py -k rest_to_flow` run separately | Exit 0, 1 passed, 4 deselected in 47.22s. Jaeger and Loki matched trace `f58f804e24d74fe4bc24c328cc6bb9e8` across REST, publisher, consumer, worker, and Flow. The spans survived the Jaeger restart and Kafka committed offset 1. All five POC03 scenarios passed across the two runs. |
| `python -m pytest -q --tb=short tests/messaging/test_poc01_restart.py tests/messaging/test_poc02_recovery.py` during parallel integration runs | Exit 1, 6 passed in 228.17s. Both POC01 cases passed. One POC02 test timed out waiting for all three partition offsets to reach 1. |
| `python -m pytest -q --tb=short tests/messaging/test_poc02_recovery.py -k three_partitions_progress_with_flow_blocked_off_loop` run separately | Exit 0, 1 passed, 4 deselected in 15.76s. Both POC01 cases and all five POC02 cases passed across the two runs. |
| `git diff --check` and `git diff --cached --check` | Exit 0. Both intentional POC04 deletions still show `AD`. |

The review of this correction found that FastStream 0.7.9's built-in worker
logging middleware formats exceptions that escape the handler. SEC-03 below
addresses that remaining subscriber path.

### SECURITY-01 and SECURITY-02 file fingerprints

The five runtime files below were the only changed entries among the 49
previously recorded POC03 file inputs. The resolved Compose service hash and
the seven local image IDs matched the historical POC03 fingerprint block.
Focused and messaging regression test inputs are also listed.

```text
07b276993092bc43e5d8c0ccb192a1fb58d3f9ddaf01a1a208061c075b8838bb  backend/jobs/management/commands/publish_job_outbox.py
a7f798f69a95b49f237dd75297a2732fa173b75c93d3dcfd1cf636899f13e3f2  backend/jobs/worker.py
ccab87a5de50ea102a168b3dbb4a1762871300ff3c47d24226980d2a555e39ed  backend/messaging/consumer.py
be04909fe6140dd150b50b7a62a576735243caa03aae2749f4fabc4a036ef462  backend/messaging/outbox.py
92dfda47d186c3924cccc84303bb2301cde70b447f7993413a62f816e907106f  backend/telemetry/database.py
07e50959fb3acd06687e3a6d17839b72a197ff7988039b156621ffb810a35268  backend/tests/messaging/test_adapters.py
7acfb728d098c05a9cafffb514a937cf16a040cb32298d17b0c32d9827d9ea5e  backend/tests/messaging/test_publisher_command.py
aa4c13945d6a0435e2582a1cce1522fd01d42e58aeca216bfb2e59c11213630d  backend/tests/messaging/test_poc01_restart.py
0e3d68aced9b45ad57dda162a7e4e70419c35fb2c658b6559c2111ce13f11b6d  backend/tests/messaging/test_poc02_recovery.py
89ccfd282ec5cdc1a80b3fb61ca9d9af85b1fe3de212d5ee4bf03ca3f94bb2d3  backend/tests/telemetry/test_propagation.py
446a6426ef09472b4cb49b6882b4aa46e075be15953ff48b525bdd6afc69d959  /tmp/traiding-sec-3.1-EbHYiq.py
```

## SEC-03 FastStream subscriber boundary

The registered subscriber now raises `RuntimeError("Diagnostic command processing failed")`
after leaving the exception handler. FastStream receives a traceback starting at
the subscriber boundary with no original cause or context. The adapter still
rewinds an unresolved Kafka delivery before the subscriber raises.

The regression invokes the registered handler with a FastStream
`KafkaAckableMessage` and an exception whose message and explicit cause contain
a private marker. It checks the partition seek, NACK status, lack of offset
commit, fixed exception text, and absence of the marker and chain from the
exception delivered to FastStream.

Commands starting with `python` use the same Compose check runner as above.

| Command | Result |
| --- | --- |
| `python -m pytest -q --tb=short tests/messaging/test_adapters.py -k registered_consumer_exports_safe_error` before runtime edits | Exit 1, 1 failed, 18 deselected in 1.35s. The registered subscriber propagated the private exception chain after rewinding the delivery. |
| `python -m pytest -q --tb=short tests/messaging/test_adapters.py tests/messaging/test_publisher_command.py tests/telemetry/test_propagation.py` | Exit 0, 26 passed in 6.11s. |
| `task backend:lint backend:format-check backend:types docker:config` | Exit 0. Ruff lint passed and 54 files were already formatted. Mypy reported no issues in 35 source files. Compose config validated. |
| `python -m pytest -q -s --tb=short tests/messaging/test_poc01_restart.py tests/messaging/test_poc02_recovery.py` | Exit 0, 7 passed in 107.01s. FastStream logged the fixed RuntimeError and its traceback during the rollback scenario. The injected error text was absent from the log. The recovered record and following record committed in order. |
| `python -m pytest -q -s --tb=short tests/b1/test_poc03_observability.py` | Exit 0, 5 passed in 219.26s. Trace `7ca7aaa20a4d4241906164c65002b21b` matched Loki and persisted after Jaeger restart, with Kafka committed offset 1. Trace `1fce3781b82946f6a4f70a5f0c0acf59` completed at offset 1 during the dual-exporter outage. The Jaeger TTL probe expired and Loki retained the 167h sample and swept the 169h sample. |
| `git diff --check` and `git diff --cached --check` | Exit 0. Both POC04 deletions still show `AD`. |

The POC01 and POC02 console evidence is in
`/tmp/traiding-sec03-poc01-poc02-vq9QE5.log` (SHA-256
`b35a4cd7ef4e99ab2b2ec5f7d916ce6090afbc8e97e2d65d9693222663bbf28e`).

### SEC-03 file fingerprints

The final hashes below supersede the corresponding SECURITY-01 and
SECURITY-02 fingerprints above.

```text
c817d53e1035ae3adba8f83fbafd18fd196b9110facf17e1b889b4e44955c028  backend/messaging/consumer.py
d95278e7752ad95e4d1abf03240a46d59ae2a99e8175df7b7b8b8e74bafb02b1  backend/tests/messaging/test_adapters.py
```

## Explicit acceptance decision

On 2026-12-08 the parent approved the current POC03 evidence with the
Promtail runtime-boundary limitation accepted explicitly. The deployed config
is project- and application-service-scoped, but the synthetic runtime marker
regression remains unable to complete because Docker timestamps are several
days behind the host and Loki rejects those entries as too old. This limitation
must remain visible in B1 gate evidence.
