# Task Context — C3-backend

Change / correction: `mvp-0a-a1-runtime`, post-QG-2 review correction round 2/5.
Agent / role: `backend_developer`.
Objective: Remove the unused migration helper seam and fail closed for host validation defaults.
Base revision: `5c5bbab`.
Allowed paths: `backend/config/settings.py`, `backend/config/startup.py` (remove only if unused), `backend/tests/test_health.py`.
Required changes: remove the unused `run_migrations` helper or wire it into the actual startup composition root; replace fail-open `ALLOWED_HOSTS=*` default with a safe local default and add/adjust focused test evidence.
Forbidden: Compose, dependency locks, validator/tests outside backend/tests, OpenSpec, execution records.
Verification: TDD focused tests, Ruff, Django checks, full backend pytest in Python 3.12 container.
Stop: report BLOCKED if the helper is used by a runtime path not found in the repository.
