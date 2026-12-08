# MVP-0A final security review (R5)

## Review target and verdict

- Target: current uncommitted MVP-0A tree at `/home/soop3k/work/tr-ai-ding`, reviewed 2026-12-07.
- Baseline: current workspace contents and current uncommitted/untracked application tree; no complete immutable SHA exists.
- Scope: correction recheck of `.env` permissions, dependency audits, secrets, ingress/CSRF, health exposure, Worker/Outbox health behavior, and image pins.
- Review mode: independent, read-only. Only this review report was written; no application or configuration files were changed.
- Verdict: **BLOCKED**. The `.env` permission finding is closed, but mandatory Python and frontend dependency audits still do not produce advisory results.

## Findings

### SEC-006 — Mandatory dependency-audit evidence remains unavailable

- Severity: **MEDIUM**
- Disposition: **BLOCKER**
- Evidence:
  - `task backend:security` reached `python -m pip_audit` and exited `201`; the check container failed DNS resolution for `pypi.org` while querying `/pypi/aiofiles/24.1.0/json` (`Temporary failure in name resolution`).
  - `task frontend:security` reached `npm audit --audit-level=high` and exited `201`; the npm audit request failed with `getaddrinfo EAI_AGAIN registry.npmjs.org` and `npm error audit endpoint returned an error`.
  - The configured native tasks are defined in `tasks/backend.yml` and `tasks/frontend.yml`; no audit threshold was weakened.
  - Prior evidence in `execution/mvp-0a-vertical-slice/tasks/security-corrections-result.md:25-28` records the same unavailable state and a prior supplemental host audit with unresolved critical `tinypool` advisories. That is not a clean result for the current locks.
- Requirement: `specification/mvp-0/SECURITY.md:5` requires pip-audit/npm audit and an explicit decision for unresolved critical vulnerabilities; `specification/mvp-0/TESTING.md:35` makes both audits mandatory.
- Exposure/impact: the exact current dependency graphs have no completed advisory verdict. This is missing mandatory evidence, not proof that the current locks are vulnerable.
- Owner/deadline: dependency/Docker owner; rerun both native audits against the current lockfiles when PyPI and npm advisory endpoints are reachable, and document decisions for every critical advisory before QG-2.

## Control recheck

- **`.env` permission — closed:** `stat -c 'path=%n mode=%a octal=%04a owner=%U:%G size=%s' .env .env.example` returned `.env mode=600 octal=0600 owner=soop3k:docker`; `git ls-files --error-unmatch .env` returned exit `1`, confirming it is not tracked. Values were not printed. `.env.example` contains placeholders only.
- **Secrets:** no tracked `.env`, private key, certificate, htpasswd file, or credential-bearing log was found. Runtime backend, publisher, and worker services require `DJANGO_SECRET_KEY` in `compose.yml:117,154,189`; `backend/config/settings.py:19-24` rejects missing or known development placeholders outside debug/test mode. No secret is passed to the Vite build in the reviewed configuration.
- **Ingress:** `compose.yml:283-303` publishes only Nginx and binds it to `127.0.0.1:${INGRESS_PORT:-8080}`. Rendered Compose inspection confirmed `host_ip: 127.0.0.1`, target `8080`, and published port `18080` under review variables. `infrastructure/nginx/nginx.conf:3-26` limits request bodies to 16 KiB and overwrites forwarded headers. The current tree therefore does not expose the unauthenticated MVP-0A HTTP ingress remotely.
- **CSRF:** `backend/config/settings.py:32-37` enables `CsrfViewMiddleware`; `backend/jobs/presentation.py:78-83,276-281` applies `csrf_protect` to both mutation views; `/api/v1/system/csrf` is defined at `backend/config/urls.py:15` and the frontend sends `X-CSRFToken` at `frontend/src/main.tsx:79-107`. No `csrf_exempt` or wildcard CORS configuration was found. The current loopback-only HTTP guard limits remote cross-site exposure. Public HTTPS/Basic Auth, same-origin production proxy behavior, and diagnostic rate limiting remain required before any non-loopback deployment.
- **Health and Worker/Outbox exposure:** `/health/live`, `/health/ready`, and `/api/v1/system/health` are defined at `backend/config/urls.py:14-17`. `backend/config/health.py:113-144` returns only bounded component names/statuses, timestamps, sanitized fixed details, and `APP_VERSION`; it does not expose credentials, URLs, connection strings, exception text, or message bodies. The Worker and Outbox entries currently report fixed `UNKNOWN` / `worker_probe_unavailable` and `outbox_probe_unavailable` at `backend/config/health.py:130-133`, so the health patch does not create a false secret-bearing probe or an external administrative channel. These endpoints remain reachable only through the loopback-bound ingress in this deployment.
- **Image pins:** every discovered external `FROM` and Compose `image:` reference is digest-qualified: `backend/Dockerfile*`, `frontend/Dockerfile*`, and `compose.yml:5,18,50,88,284`. Local `traiding-backend:0.1.0` and `traiding-frontend:0.1.0` references are build outputs, not mutable external pulls. No mutable external image reference was found.

## Evidence limitations and disposition

- `docker compose config` rendering confirmed the loopback binding and pinned image references; no intrusive scan or live diagnostic mutation was performed.
- SEC-008 from R4 (group/other-readable `.env`) is **CLOSED** by the verified `0600` mode.
- The pre-existing public-deployment limitation remains **REQUIRED_BEFORE_RELEASE** for any non-loopback/public deployment: approved TLS/Basic Auth material and diagnostic mutation rate limiting are not provisioned in this MVP-0A tree. This is not a current remote exposure while the loopback bind remains unchanged.
- Parent owns the final QG-2 gate verdict. This report does not waive missing mandatory audit evidence or authorize public deployment.
