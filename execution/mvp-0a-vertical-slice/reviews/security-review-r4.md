# MVP-0A targeted security review (R4)

## Review target and verdict

- Target: current uncommitted MVP-0A tree at `/home/soop3k/work/tr-ai-ding`, reviewed 2026-12-07.
- Baseline: current workspace contents and current uncommitted/untracked application tree; no complete immutable SHA exists.
- Scope: latest-correction recheck of secrets, CSRF/loopback ingress, health detail exposure, database timeout configuration, Kafka validation/logging, image pins and dependency audits.
- Review mode: independent, read-only. No application, test or configuration files were changed; this report is the only file written.
- Verdict: **BLOCKED**. The mandatory native dependency audits still have no advisory result, and a confirmed local secret-file permission violation must be corrected before treating the tree as release-ready.

## Findings

### SEC-006 — Mandatory dependency-audit evidence remains unavailable

- Severity: **MEDIUM**
- Disposition: **BLOCKER**
- Evidence:
  - `tasks/backend.yml:15-18` invokes `python -m pip_audit`; `backend/requirements/dev.txt:293` supplies `pip-audit==2.9.0`.
  - Fresh command `task backend:security` reached pip-audit and exited `201`; the container failed DNS resolution for `pypi.org` while querying `/pypi/aiofiles/24.1.0/json`.
  - Fresh command `task frontend:security` reached `npm audit --audit-level=high` and exited `201`; the npm audit endpoint failed with `EAI_AGAIN registry.npmjs.org`.
  - Retained evidence in `execution/mvp-0a-vertical-slice/tasks/security-corrections-result.md:25-28` records the same unresolved state and a prior supplemental host audit with two critical `tinypool` advisories. That is not a current clean audit or a critical-advisory decision.
- Requirement: `specification/mvp-0/SECURITY.md:5` requires pip-audit/npm audit and an explicit decision for unresolved critical vulnerabilities; `specification/mvp-0/TESTING.md:35` makes both audits mandatory.
- Exposure/impact: the exact current dependency graphs have no completed advisory verdict, so dependency exposure cannot be established. This is missing mandatory evidence, not proof that the current locks are vulnerable.
- Owner/deadline: dependency/Docker owner; rerun both native audits against the current locks when both advisory endpoints are reachable and document decisions for every critical advisory before QG-2.

### SEC-008 — Local `.env` is readable by group and other users

- Severity: **HIGH**
- Disposition: **BLOCKER**
- Evidence:
  - `stat -c 'path=%n mode=%a owner=%U:%G size=%s' .env` returned `path=.env mode=664 owner=soop3k:docker size=332`.
  - The file contains credential-bearing variables including `POSTGRES_PASSWORD` and `DJANGO_SECRET_KEY` (names inspected with values redacted); it is ignored by Git but present in the current workspace.
- Requirement: `specification/mvp-0/CONFIGURATION.md:11` requires `.env` mode `600` and real credentials outside Git. The repository `.gitignore:152-155,224-226` correctly excludes `.env`, but exclusion from Git does not protect a readable local file.
- Exposure/impact: users in the file's group and all users because of the `664` mode can read database and Django secret material. This can enable database access and Django signing/session/CSRF forgery if the file is used by the running stack.
- Owner/deadline: deployment/operator owner; immediately run `chmod 600 .env` (or recreate it with mode `600`) and verify permissions before any release or shared-host use. Values were not printed or copied into this report.

## Control recheck — no additional finding

- Secrets in tracked/configured artifacts: `.env.example:1-12` contains placeholders only; `compose.yml:117,154,189` requires `DJANGO_SECRET_KEY`; `backend/config/settings.py:19-24` rejects missing or known placeholder secrets outside debug/test mode. No tracked private key, certificate, htpasswd file or credential-bearing log was found. The local `.env` permission issue is reported separately as SEC-008.
- CSRF and ingress: `backend/config/settings.py:32-37` enables `CsrfViewMiddleware`; `backend/jobs/presentation.py:78-83,276-281` applies `csrf_protect` to both mutation views. `compose.yml:283-303` publishes only Nginx and binds it to `127.0.0.1:${INGRESS_PORT:-8080}`; rendered Compose output showed `host_ip: 127.0.0.1`, target `8080`, published `8080`. `infrastructure/nginx/nginx.conf:3,9-26` caps bodies at 16 KiB and overwrites forwarded headers. No current remote ingress or cross-site exposure is claimed. Public TLS/Basic Auth and rate limiting remain a pre-public-deployment requirement, not an MVP-0A control supplied here.
- Health detail: `backend/config/health.py:113-142` exposes component names, UP/DOWN/UNKNOWN status, bounded reason strings, timestamp and `APP_VERSION`; it does not return credentials, URLs, connection strings or exception text. The endpoint is loopback-reachable only through the current Compose ingress. `backend/config/health.py:20-36,71-77` applies the configured positive integer database connect timeout (default `1`) and restores the original connection option; no timeout-related security defect was found in the reviewed path.
- Kafka validation/logging: `backend/messaging/consumer.py:54-75` uses strict Pydantic envelopes (`extra="forbid"`, UUID/enum/literal/date validation); `:93-110` acknowledges malformed records without logging their body and emits only sanitized delivery metadata/counter; `:112-121` acknowledges valid records only after processing. No injection or malformed-record logging leak was found.
- Image pins: all external `FROM` and Compose `image:` references in `backend/Dockerfile*`, `frontend/Dockerfile*` and `compose.yml:5,18,50,88,284` are digest-qualified. Locally built `traiding-backend:0.1.0` and `traiding-frontend:0.1.0` are not external pulls. No mutable external base reference was found in the reviewed tree.

## Evidence limitations and disposition

- `git diff --check` exited `0`; Compose rendering with `.env.example` and review-only required variables exited `0` and confirmed loopback binding. These checks do not replace the blocked audits.
- No live mutation or intrusive scan was performed. Existing E2E/Jaeger evidence is retained but not re-run by this targeted review.
- SEC-004 from R3 (anonymous diagnostic operations safe only under loopback) remains **REQUIRED_BEFORE_RELEASE** for any non-loopback/public deployment; it is not a current remote exposure while the binding at `compose.yml:289` remains loopback-only.
- Parent owns the final QG-2 gate verdict. This report does not waive missing mandatory audit evidence, the SEC-008 permission defect, or the pre-public TLS/Basic Auth requirement.
