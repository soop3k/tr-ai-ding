# MVP-0A security corrections — SEC-001, SEC-003, SEC-006

Date: 2026-12-07  
Branch: `mvp-0a-vertical-slice`  
Base observed: `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2`  
Scope: ingress/security/secret-validation and native dependency-audit wiring only.

## Corrections

- SEC-001: the unauthenticated HTTP ingress is now an explicit MVP-0A loopback release guard. Compose binds only `127.0.0.1`; `INGRESS_HOST` is no longer configurable. TLS/Basic Auth material is not present in this workspace, so this is not claimed as public HTTPS/Basic Auth security. Nginx also caps request bodies at 16 KiB and overwrites forwarded client headers.
- SEC-003: non-debug/non-test Django startup raises `ImproperlyConfigured` when `DJANGO_SECRET_KEY` is missing or one of the known development placeholders. Compose rejects unset or empty secrets for backend, publisher, and worker services. Debug/test configuration retains an explicit development default for isolated checks.
- SEC-006: `pip-audit==2.9.0` and its resolver-generated dependencies were added to the locked development requirements. The check image installs the lock and the existing native `backend:security` task invokes `python -m pip_audit`. Both Python images now use the same pinned Python 3.12 slim digest.

## Evidence

| Check | Result | Exact command / evidence |
|---|---|---|
| Compose syntax | PASS | `DJANGO_SECRET_KEY=review-only POSTGRES_DB=traiding POSTGRES_USER=traiding POSTGRES_PASSWORD=review-only KAFKA_KRAFT_CLUSTER_ID=MVP0A_REVIEW docker compose config --quiet` — exit 0 |
| Loopback binding | PASS | Rendered Compose ingress port has `host_ip: 127.0.0.1`, target `8080`, published `18080`; no `INGRESS_HOST` binding remains |
| Nginx syntax | PASS | `docker run --rm --add-host backend:127.0.0.1 --add-host frontend:127.0.0.1 -v "$PWD/infrastructure/nginx/nginx.conf:/etc/nginx/nginx.conf:ro" nginx:1.27.3-alpine@sha256:814a8e88df978ade80e584cc5b333144b9372a8e3c98872d07137dbf3b44d0e4 nginx -t` — exit 0 |
| Secret validation | PASS | Debug import exit 0; production missing-secret import exit 1 with `DJANGO_SECRET_KEY must be set outside DEBUG/test mode`; production placeholder import exit 1 with `DJANGO_SECRET_KEY must not use a development placeholder` |
| Backend check image | PASS | `docker compose --profile checks build backend-check` — exit 0; image reports `pip-audit 2.9.0` |
| Backend production image | PASS | `docker compose build backend` — exit 0 using `python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016` |
| Django/Ruff targeted checks | PASS | Writable-cache native container command ran Ruff check, Ruff format check, and `python manage.py check` — exit 0 |
| Backend dependency audit | BLOCKED | `task backend:security` reached `python -m pip_audit`, but PyPI advisory lookup failed with DNS resolution failure for `pypi.org`; exit 201 |
| Frontend dependency audit | BLOCKED | `task frontend:security` reached `npm audit --audit-level=high`, but the npm audit endpoint failed with `EAI_AGAIN registry.npmjs.org`; exit 201 |

The retained independent security evidence records the last available host-side frontend audit as 15 vulnerabilities, including two critical `tinypool` advisories, one high `@eslint/plugin-kit` advisory, and moderate Vite/Vitest/esbuild/minimatch advisories. The configured container runner could not refresh that result because registry DNS was unavailable; no threshold was weakened.

## Gate disposition

**BLOCKED for SEC-006 evidence** until PyPI and npm advisory endpoints are reachable and both configured audits complete against these exact locks. SEC-001 is limited to loopback and therefore does not claim public deployment security; public TLS/Basic Auth remains deferred until approved certificate and auth material is supplied.
