# MVP-0A final security review (R3)

## Review target and verdict

- Target: current uncommitted MVP-0A workspace at `/home/soop3k/work/tr-ai-ding`; no immutable commit SHA exists for the complete tree.
- Scope: secrets, ingress/CSRF, Kafka message validation, logging/PII, health exposure, image digest pins, dependency-audit evidence and operational security risks against the approved MVP-0A and MVP-0 requirements.
- Review mode: read-only. This review wrote only this report; no code, services, data or commits were changed.
- Verdict: **BLOCKED**. The current loopback ingress guard, CSRF protection, message validation, telemetry redaction and image pinning are evidenced. Mandatory Python and frontend dependency audits remain unavailable because both registry advisory endpoints fail DNS resolution.

## Findings

### SEC-006 — Dependency-audit evidence is unavailable

- Severity: **MEDIUM**
- Disposition: **BLOCKER**
- Evidence:
  - `tasks/backend.yml:15-18` invokes `python -m pip_audit`; `backend/requirements/dev.txt` contains `pip-audit==2.9.0`.
  - Current command `task backend:security` reached pip-audit and exited 201 with `NameResolutionError` for `pypi.org` (`Temporary failure in name resolution`).
  - Current command `task frontend:security` reached `npm audit --audit-level=high` and exited 1 with `EAI_AGAIN registry.npmjs.org` / `npm error audit endpoint returned an error`.
  - Retained evidence in `execution/mvp-0a-vertical-slice/tasks/security-corrections-result.md:25-28` records the same unresolved audit state and the last supplemental host audit, including two critical `tinypool` advisories. That result is not a current clean audit.
- Requirement: `specification/mvp-0/SECURITY.md:5` requires pip-audit/npm audit and an explicit decision for unresolved critical vulnerabilities; `specification/mvp-0/TESTING.md:35` makes both audits mandatory.
- Exposure/impact: the exact locked dependency graphs have no current advisory verdict, so release risk and any critical-advisory decision cannot be established. This is missing mandatory evidence, not proof that the current locks are vulnerable.
- Owner/deadline: dependency/Docker owner; rerun both native audits against the current locks when PyPI and npm advisory endpoints are reachable, and record decisions for every critical advisory before QG-2.

### SEC-004 — Anonymous diagnostic/API operations are safe only at the loopback boundary

- Severity: **MEDIUM**
- Disposition: **REQUIRED_BEFORE_RELEASE** — before any non-loopback/public deployment.
- Evidence:
  - `compose.yml:289` binds the only host-published ingress as `127.0.0.1:${INGRESS_PORT:-8080}:8080`; `compose.yml:289-290` contains no configurable external bind.
  - `backend/jobs/presentation.py:78-83,276-281` leaves create and retry endpoints unauthenticated, and `backend/jobs/presentation.py:168-220` exposes unauthenticated job/history reads. `infrastructure/nginx/nginx.conf:3` caps bodies at 16 KiB, but no rate-limit directive or backend 429 limiter is present.
  - The proxy overwrites forwarded headers at `infrastructure/nginx/nginx.conf:9-26`, and the runtime/internal network has no host-published DB, Kafka, OTLP or Jaeger ports in `compose.yml:6-11,18-38,50-87,115-220`.
- Requirement: `specification/mvp-0/stage-a/SCOPE.md` requires that the runtime not expose an unsecured API; `specification/mvp-0/SECURITY.md:1-2,6` requires Nginx-only public ingress with TLS/Basic Auth and rate limiting for diagnostic mutations.
- Exposure/impact: if the loopback binding is changed or bypassed, any network client can create, enumerate, read and retry jobs, enabling resource exhaustion and job/result disclosure. The current binding prevents that from being a current remote exposure.
- Owner/deadline: API/proxy/deployment owner; provision approved HTTPS/Basic Auth and diagnostic mutation rate limiting before public exposure, then obtain a fresh security review.

### SEC-007 — Image provenance is closed for the current tree

- Severity: **MEDIUM**
- Disposition: **CLOSED** for this review baseline.
- Evidence:
  - Current scan of `compose.yml`, `backend/Dockerfile*` and `frontend/Dockerfile*` found digest-qualified external references for Jaeger, Postgres, Kafka, Nginx, Python, Node and Playwright; for example `compose.yml:5`, `compose.yml:18`, `compose.yml:50`, `compose.yml:284`, `backend/Dockerfile:1`, `frontend/Dockerfile:1,7`, and `frontend/Dockerfile.e2e:1`.
  - `execution/mvp-0a-vertical-slice/tasks/image-provenance-result.md:5-20` records successful digest inspection/build evidence and states that no mutable Jaeger, frontend build/check or E2E base reference remains.
  - Current `docker compose --env-file .env.example config --quiet` exited 0.
- Requirement: `specification/mvp-0/CONFIGURATION.md:2` requires pinned images and lockfiles.
- Assessment: the R2 mutable-image finding is closed. Reverify image RepoDigests if any image reference changes before release.
- Owner/deadline: Docker/dependency owner; ongoing at each release revision.

## Controls reviewed

- Secrets: no tracked `.env`, private key, certificate, htpasswd or log file was found by the repository file scan. `.env.example:1-11` contains placeholders only; `compose.yml:117,154,189` requires `DJANGO_SECRET_KEY` for runtime services, and `backend/config/settings.py:19-24` rejects missing or known placeholder secrets outside debug/test mode. The `test-only-secret` at `compose.yml:235` is confined to the check profile. No secret finding.
- CSRF: `backend/config/settings.py:36` enables Django CSRF middleware; `backend/jobs/presentation.py:78-83,276-281` applies `csrf_protect` to both mutation views; `backend/tests/jobs/test_diagnostic_jobs.py:166-187` verifies token issuance and rejection without a token. The frontend obtains the dedicated token at `frontend/src/main.tsx:79-95`. Current HTTP exposure is loopback-only. Public HTTPS/Origin/Referer behavior and secure-cookie deployment settings must be reverified when the public boundary is introduced; no current remote CSRF exposure is claimed.
- Kafka validation: `backend/messaging/consumer.py:54-75` uses Pydantic models with `extra="forbid"`, UUID/enum/literal/date validation and bounded schema fields; `backend/messaging/consumer.py:93-110` acknowledges malformed records without logging their body. `backend/messaging/consumer.py:112-121` acknowledges valid messages only after worker processing returns. No injection or malformed-message bypass was found in the reviewed path.
- Logging/PII/telemetry: malformed bodies are excluded from logs at `backend/messaging/consumer.py:96-107`; HTTP spans contain method/path/status only at `backend/telemetry/middleware.py:22-29`; propagation sanitizes trace/correlation identifiers and records only payload presence at `backend/telemetry/propagation.py:129-138`. No raw credentials, request bodies or tokens are emitted by the reviewed code. Retention/cleanup evidence remains an operational acceptance item, not a closed security control.
- Health exposure: `/health/live`, `/health/ready` and `/api/v1/system/health` are defined at `backend/config/urls.py:13-17`. The detailed health endpoint reports component names, statuses, bounded reason strings and application version (`backend/config/health.py:93-132`) but no credentials or connection strings. It is reachable only through the loopback-bound ingress in this MVP-0A deployment.
- Current mechanical evidence: `git diff --check` exited 0; Compose config validation exited 0. These checks do not replace the blocked dependency audits.

## Evidence limitations

- The workspace is uncommitted and includes untracked application files; this report identifies the target by path and current file contents rather than a final SHA.
- No live diagnostic mutation was issued by this read-only review. Existing recorded E2E evidence is retained, but this report does not claim a fresh end-to-end trace or public ingress test.
- Parent owns the final QG-2 gate verdict. This report supplies independent current-revision security evidence; it does not waive missing mandatory audit evidence or authorize public deployment.
