# MVP-0A security review

## Review target and verdict

- Target: current integrated workspace on branch `mvp-0a-vertical-slice`, base `eea80bb`; source is uncommitted, so no immutable reviewed SHA exists.
- Scope: CSRF/Origin and proxy/browser boundary; Kafka/Compose/topic initialization; secrets and telemetry; dependency provenance; Docker hardening; frontend API error handling.
- Verdict: **BLOCKED**.

The current revision has confirmed mandatory security-boundary gaps, and required dependency-security evidence is unavailable. The parent owns the QG-2 gate decision; this report is independent security evidence only.

## Findings

### SEC-001 — Public ingress has no TLS or Basic Auth

- Severity: **HIGH**
- Disposition: **BLOCKER** — fix before MVP-0A release
- Evidence: `compose.yml:272-302` exposes only an HTTP Nginx listener and has no authentication configuration. `infrastructure/nginx/nginx.conf:1-23` contains no TLS, redirect, or `auth_basic` directives. The current service list has no auth/TLS companion service.
- Requirement: `specification/mvp-0/SECURITY.md:2-3`; `specification/mvp-0/stage-a/SCOPE.md` requires that the runtime not expose an unsecured API.
- Exposure/impact: the default bind is loopback, which limits the default local deployment, but `INGRESS_HOST` is configurable and the configuration provides no control preventing a public HTTP deployment. Any deployment that binds the ingress beyond loopback exposes unauthenticated mutation and job/status data.
- Owner: proxy/deployment owner.
- Minimal remediation: add the approved TLS termination/HTTP redirect and Basic Auth at the sole ingress, or keep the service provably loopback-only for this stage with an explicit release guard and documented deferred gate. Do not pass an externally reachable deployment without the approved boundary.
- Deadline: before MVP-0A QG-2/release.

### SEC-002 — End-to-end telemetry/Jaeger is absent, so safe-telemetry and trace evidence cannot be established

- Severity: **HIGH**
- Disposition: **BLOCKER** — mandatory acceptance/evidence missing
- Evidence: `compose.yml` has no Jaeger or OTLP service; `docker compose config --services` returned only `kafka`, `kafka-init`, `postgres`, `backend`, `frontend`, `ingress`, `jobs-publisher`, and `jobs-worker`. `backend/telemetry/propagation.py` contains helpers, but `rg` found no runtime callers, exporter setup, span instrumentation, or OTLP configuration. `openspec/changes/mvp-0a-vertical-slice/tasks.md:22` leaves task 4.2 incomplete.
- Requirement: `openspec/changes/mvp-0a-vertical-slice/proposal.md:9,13`; diagnostic-job spec safe telemetry requirement; `specification/mvp-0/stage-a/ACCEPTANCE_CRITERIA.md:A-AC06`; `specification/mvp-0/OBSERVABILITY.md`.
- Exposure/impact: absence of telemetry means the required REST→outbox→Kafka→worker→Flow correlation is not delivered and the required absence of credentials/tokens in emitted spans/logs is unverified. The helper's payload-presence redaction is not evidence that the actual runtime path is safe.
- Owner: observability/backend owner.
- Minimal remediation: wire the approved OTel instrumentation and Jaeger path, keep payload/credential redaction at every boundary, and produce a real-stack trace plus negative secret-exposure evidence for the integrated revision.
- Deadline: before MVP-0A QG-2/release.

### SEC-003 — Production secret configuration has a predictable fallback

- Severity: **MEDIUM**
- Disposition: **BLOCKER** — unsafe production configuration
- Evidence: `backend/config/settings.py:6` defaults `SECRET_KEY` to the literal `foundation-development-key` when `DJANGO_SECRET_KEY` is absent. `compose.yml:83-86` and related worker/publisher entries pass the variable without enforcing that it is non-empty. `.env.example:5-8` contains shared placeholder credentials.
- Requirement: `specification/mvp-0/SECURITY.md:5` requires secrets outside Git; `specification/mvp-0/SECURITY.md:3` requires `DEBUG=False` and controlled deployment configuration.
- Exposure/impact: a misconfigured deployment silently runs with a known signing secret. This is unsafe for Django security mechanisms and makes configuration failure non-obvious. The current slice has no user authentication, but that does not make a known production secret acceptable.
- Owner: backend/config and deployment owner.
- Minimal remediation: fail startup when `DJANGO_SECRET_KEY` is missing or clearly a development placeholder in non-test mode; inject secrets through deployment configuration and keep examples unmistakably non-production.
- Deadline: before MVP-0A QG-2/release.

### SEC-004 — Anonymous diagnostic mutation has no abuse control or request-size bound

- Severity: **MEDIUM**
- Disposition: **REQUIRED_BEFORE_RELEASE** — before any non-loopback/public deployment
- Evidence: `backend/jobs/presentation.py:78-83,276-281` explicitly sets empty authentication/permission classes for both mutation endpoints. `infrastructure/nginx/nginx.conf:4-22` has no `client_max_body_size` or request rate limit. No backend throttling or payload-size policy is present.
- Requirement: `specification/mvp-0/SECURITY.md:6` calls for diagnostic mutation rate limiting and a 16 KB payload limit; `specification/mvp-0/REST_API.md:25` defines `429 RATE_LIMITED`.
- Exposure/impact: once the ingress is reachable beyond loopback, an unauthenticated caller can create arbitrary numbers of durable jobs and send oversized bodies, consuming DB/Kafka/worker resources. CSRF protects browser cross-site requests but does not protect direct non-browser clients or provide rate limiting.
- Owner: API/proxy owner.
- Minimal remediation: enforce the approved body-size limit at the proxy and serializer/parser boundary, add a bounded diagnostic mutation throttle returning 429, and retain CSRF/Origin checks.
- Deadline: before public exposure; before final MVP-0 acceptance if the ingress is not strictly loopback-only.

### SEC-005 — Forwarded-header handling does not meet the trusted-proxy boundary

- Severity: **LOW**
- Disposition: **TECHNICAL_DEBT** — owner must close before proxy-dependent security controls
- Evidence: `infrastructure/nginx/nginx.conf:8` uses `$proxy_add_x_forwarded_for`, which preserves a client-supplied `X-Forwarded-For` value instead of overwriting it. `backend/config/settings.py` has no `SECURE_PROXY_SSL_HEADER` configuration. The backend currently does not use this header for authorization, but future logging/rate limiting would receive spoofable client data, and HTTPS-origin handling is not configured for TLS termination.
- Requirement: `specification/mvp-0/SECURITY.md:3-4` requires Nginx to overwrite trusted forwarded headers and Django to trust proxy TLS only from the proxy.
- Exposure/impact: spoofed client IP attribution and incorrect secure-request state can undermine future abuse controls and HTTPS CSRF/Referer behavior.
- Owner: proxy/backend configuration owner.
- Minimal remediation: overwrite forwarded headers at Nginx, configure `SECURE_PROXY_SSL_HEADER` only for the trusted proxy path, and add the deployed HTTPS origin to the explicit CSRF trusted-origin policy.
- Deadline: before enabling public HTTPS/rate limiting.

### SEC-006 — Backend dependency audit and lock provenance are not release-grade

- Severity: **MEDIUM**
- Disposition: **REQUIRED_BEFORE_RELEASE** — named gate: MVP-0A QG-2
- Evidence: `task backend:security` failed because `python -m pip_audit` is unavailable in `backend-check` (`No module named pip_audit`). `task frontend:security` failed because the container could not reach the npm audit endpoint. A host `npm --prefix frontend audit --audit-level=high` found 15 vulnerabilities, including two critical `tinypool` advisories, one high `@eslint/plugin-kit` advisory, and moderate Vite/Vitest/esbuild/minimatch advisories. The affected packages are principally dev/build tooling, so production reachability is not established. `backend/requirements/base.txt:2-5` is pip-compiled but contains no per-artifact hashes and records `--no-index`; `backend/Dockerfile:1,6` uses mutable `python:3.12-slim` and installs from the unhashed lock.
- Requirement: `specification/mvp-0/SECURITY.md:5`; `specification/mvp-0/TESTING.md:35` requires pip-audit/npm audit and requires an explicit decision for unresolved critical vulnerabilities; `specification/mvp-0/CONFIGURATION.md:2` requires pinned images and lockfiles.
- Exposure/impact: there is no current backend vulnerability result, and the frontend critical findings are not shown to be in the shipped static runtime. However, the required audit evidence is missing and Python artifact provenance is weaker than the approved reproducibility/security boundary.
- Owner: dependency/Docker owner.
- Minimal remediation: make the native audit tools available in the check image, rerun against the exact integrated lockfiles, record reachability/decision for each critical advisory, and use hash-verified Python installs plus digest-pinned base images where the approved build policy requires it.
- Deadline: before MVP-0A QG-2.

## Controls verified / no security finding

- Kafka and storage services have no host-published ports in the rendered Compose configuration; the runtime network is marked internal. Kafka auto-topic creation is disabled (`compose.yml:52`), and `kafka-init` idempotently creates `system.commands` and `system.events` (`compose.yml:88-111`) before publisher/worker startup. This is a useful hardening control. Kafka remains plaintext inside the isolated network (`compose.yml:45-47`); that is an accepted local-network trade-off only while the network is not exposed.
- Compose uses read-only filesystems, `no-new-privileges`, and dropped capabilities for backend, Kafka, PostgreSQL, init, and ingress. The ingress runs as UID/GID 101. The application Dockerfiles themselves do not set a non-root `USER`, and the frontend service does not repeat the ingress hardening; this is recorded as Docker hardening debt rather than a standalone exploitable defect because those services have no host-published ports.
- Current source includes Django `CsrfViewMiddleware` and `csrf_protect` on both mutation views (`backend/config/settings.py:14-18`, `backend/jobs/presentation.py:78,276`), and the frontend fetches a same-origin CSRF token and sends `X-CSRFToken` (`frontend/src/main.tsx:52-66`). The existing focused test covers missing-token rejection. A live cross-site probe was not credited: the running Compose containers predate the current source revision and unexpectedly returned 202, so that result is stale-environment evidence requiring refresh, not a conclusion about the current source.
- Frontend `readJson` safely falls back when a proxy returns non-JSON and React renders server strings as text (`frontend/src/main.tsx:35-49,164-167`); it does not fabricate a checksum on errors. The catch path intentionally replaces server details with a generic message (`frontend/src/main.tsx:136-140`), which is an API/UX correctness limitation owned by the frontend specialist, not a security vulnerability.

## Evidence limitations

- No immutable current SHA exists because the reviewed implementation is uncommitted.
- Backend pip-audit did not run; frontend container audit did not run due registry DNS/network failure. The host npm audit result is supplemental only.
- The live Compose stack was not rebuilt from the current workspace before the probe; runtime observations from it are not used to close current-revision findings.
