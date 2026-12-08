# MVP-0A targeted security re-review (R2)

## Review target and verdict

- Target: current integrated workspace at `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`, plus the uncommitted MVP-0A implementation and security corrections present in the workspace.
- Scope: correction review of SEC-001, SEC-002, SEC-003 and SEC-006; affected Compose/Nginx/settings/Docker/telemetry/audit boundaries; newly introduced material security risk.
- Review mode: read-only. No files, commits, services or persistent application data were changed by this review.
- Verdict: **BLOCKED**. SEC-001, SEC-002 and SEC-003 are closed for the loopback MVP-0A boundary. SEC-006 remains blocked because both mandatory native audits fail before producing advisory results due environment DNS failure. A new mandatory image-provenance defect remains open.

## Finding dispositions

### SEC-001 — Loopback-only unauthenticated ingress

- Severity: **HIGH**
- Current disposition: **CLOSED for MVP-0A loopback scope; public deployment remains deferred**
- Evidence: `compose.yml:283-303` binds the only host-published ingress port as `127.0.0.1:${INGRESS_PORT:-8080}:8080`; rendered Compose evidence showed `host_ip: 127.0.0.1`, target `8080`, published `18080`. `rg` found no configurable `INGRESS_HOST` binding. `docker port traiding-mvp0-ingress-1` returned no externally bound port in the current live state.
- Requirement: `specification/mvp-0/SECURITY.md:2-3` and the prior SEC-001 release-boundary decision.
- Assessment: the correction establishes the approved local-stage guard. It does not provide TLS or Basic Auth, so this closure applies only while the host binding remains loopback-only. A later public deployment requires the approved HTTPS/Basic Auth material and a fresh security review.
- Owner/deadline: deployment owner; before any non-loopback/public deployment.

### SEC-002 — Telemetry safety and end-to-end exporter wiring

- Severity: **HIGH**
- Current disposition: **CLOSED for current MVP-0A security scope; observability retention evidence remains outside this security closure**
- Evidence: `compose.yml:4-15,122-125,157-160,192-195` defines Jaeger and OTLP endpoints for backend, publisher and worker. `backend/telemetry/middleware.py:17-29`, `backend/messaging/outbox.py:93-105`, `backend/messaging/consumer.py:57-86`, `backend/jobs/worker.py:145-187`, and `backend/diagnostics/flow.py:179-187` emit bounded operation/technical attributes without raw payloads, credentials or tokens. `backend/messaging/consumer.py:60-75` explicitly logs malformed envelopes without the body. `backend/tests/telemetry/test_propagation.py` and `backend/tests/messaging/test_adapters.py` are covered by the focused check: `10 passed`.
- Live evidence: `docker exec traiding-mvp0-jaeger-1 wget -qO- http://127.0.0.1:16686/api/services` returned `traiding-backend`, `traiding-jobs-publisher`, `traiding-jobs-worker`, and `jaeger-all-in-one`. A live backend trace query returned spans containing only HTTP method/status/path and standard OTel resource metadata; no payload, secret, token, cookie or Authorization attributes were present.
- Requirement: `specification/mvp-0/SECURITY.md:5` and `specification/mvp-0/OBSERVABILITY.md:4-8`.
- Assessment: exporter wiring and the reviewed redaction boundary now exist. No diagnostic mutation was issued during this read-only review, so the live trace sample is health traffic; the source-level review and focused tests support closure of the prior “telemetry absent/safety unverified” finding. Jaeger’s seven-day retention/cleanup proof is not claimed here and remains an observability acceptance item.
- Owner/deadline: observability owner; retain the existing QG-2 retention/cleanup evidence requirement.

### SEC-003 — Predictable production secret fallback

- Severity: **MEDIUM**
- Current disposition: **CLOSED**
- Evidence: `backend/config/settings.py:19-24` raises `ImproperlyConfigured` when the secret is missing outside debug/test mode and rejects known development placeholders. `compose.yml:117,154,189` uses required interpolation for backend, publisher and worker. Native checks reproduced both failures: missing secret exited 1 with `DJANGO_SECRET_KEY must be set outside DEBUG/test mode`; `change-me-local-only` exited 1 with `DJANGO_SECRET_KEY must not use a development placeholder`.
- Requirement: `specification/mvp-0/SECURITY.md:3,5`.
- Assessment: production startup is fail-closed while explicit debug/test settings retain the isolated development default. No known fallback remains reachable in non-debug/non-test mode.
- Owner/deadline: backend/config and deployment owner; closed for this revision.

### SEC-004 — Anonymous diagnostic abuse controls

- Severity: **MEDIUM**
- Current disposition: **REQUIRED_BEFORE_RELEASE** — before any non-loopback/public deployment
- Evidence retained from prior review: mutation views remain anonymous at `backend/jobs/presentation.py:78-83,276-281`; body size is now capped at `infrastructure/nginx/nginx.conf:3`, but no backend/proxy rate limit returning the specified 429 was found.
- Assessment: the loopback guard prevents this from being a current public exposure in MVP-0A. It is not closed for a later public boundary.
- Owner/deadline: API/proxy owner; before public exposure and before the approved public release gate.

### SEC-005 — Trusted forwarded-header boundary

- Severity: **LOW**
- Current disposition: **CLOSED for the corrected proxy behavior; proxy-TLS settings remain a future public-deployment prerequisite**
- Evidence: `infrastructure/nginx/nginx.conf:9-26` overwrites `Host`, `X-Real-IP`, `X-Forwarded-For` and `X-Forwarded-Proto` from Nginx-controlled values. Nginx syntax check passed with the pinned Nginx image. The current ingress is HTTP loopback-only, so no public TLS termination is being claimed.
- Owner/deadline: proxy/backend configuration owner; reverify when public HTTPS is introduced.

### SEC-006 — Dependency audit evidence and lock/image provenance

- Severity: **MEDIUM**
- Current disposition: **BLOCKER** — mandatory QG-2 evidence remains unavailable
- Evidence: `backend/requirements/dev.txt:293` now includes `pip-audit==2.9.0`; `backend/Dockerfile.check:1-5` installs the check lock and `tasks/backend.yml:15-18` invokes the native auditor. `task backend:security` reached pip-audit but exited 201 because `pypi.org` DNS resolution failed. `task frontend:security` reached `npm audit` but exited 201 because `registry.npmjs.org` returned `EAI_AGAIN`. These are environment-blocked audits, not source-level vulnerability results. The prior host-side frontend result of 15 advisories, including two critical `tinypool` advisories, remains unrefreshed and cannot be treated as cleared.
- Requirement: `specification/mvp-0/SECURITY.md:5` and `specification/mvp-0/TESTING.md:35`.
- Exposure/impact: the exact current dependency graph has no completed advisory result, so release risk and the unresolved critical-advisory decision cannot be established. This is a mandatory evidence block, not proof that the current locks are vulnerable.
- Minimal remediation: rerun both configured native audits against the current locks when PyPI/npm advisory endpoints are reachable; record reachability and an explicit decision for every critical advisory.
- Owner/deadline: dependency/Docker owner; before MVP-0A QG-2.

### SEC-007 — Mutable container image references remain in the corrected workspace

- Severity: **MEDIUM**
- Current disposition: **BLOCKER** — mandatory configuration requirement currently violated
- Evidence: `compose.yml:5` uses `jaegertracing/all-in-one:1.62.0` without a digest. `frontend/Dockerfile:1,7`, `frontend/Dockerfile.check:1`, and `frontend/Dockerfile.e2e:1` use mutable tags (`node:22-alpine`, `nginx:1.27.3-alpine`, `mcr.microsoft.com/playwright:v1.49.1-noble`). The backend and Compose Kafka/Postgres/Nginx references were digest-pinned, but the new Jaeger service and frontend build/check images were not.
- Requirement: `specification/mvp-0/CONFIGURATION.md:2`, which requires pinned images and lockfiles.
- Exposure/impact: a rebuild can resolve different image contents under the same tag, creating a supply-chain/reproducibility boundary that is especially relevant to the newly introduced telemetry service and shipped frontend artifact. This is a concrete source/configuration defect, independent of the blocked advisory network.
- Minimal remediation: pin every runtime, build/check and E2E base image to an approved immutable digest and verify the resulting images at the release revision.
- Owner/deadline: Docker/dependency owner; before MVP-0A QG-2.

## Controls reverified

- `docker compose config --quiet` passed with review-only values; rendered configuration showed no host-published DB, Kafka, OTLP or Jaeger ports and marked `runtime` internal.
- Nginx `-t` passed using the pinned Nginx image.
- Focused telemetry/messaging tests passed: `10 passed` (only expected read-only pytest-cache warnings).
- Current Compose services showed the ingress published only on `127.0.0.1:18080`; the backend and frontend have no host-published ports.
- The live Jaeger service endpoint was reachable only from the Docker network in this review; it was not host-published or proxied by the current Nginx configuration.

## Evidence limitations

- The implementation remains uncommitted; the reviewed workspace has no immutable post-correction SHA beyond the repository base revision.
- Both native dependency audits are blocked by external registry DNS/advisory endpoint resolution. No clean audit result is claimed.
- The live Compose stack was not used for a diagnostic mutation because this was a read-only review. Live trace evidence therefore samples health traffic; diagnostic-path safety is additionally supported by source inspection and focused tests.
- Parent owns the final QG-2 gate verdict; this report supplies independent current-revision security evidence only.
