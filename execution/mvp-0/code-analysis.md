# Code analysis — MVP-0

## Baseline

- HEAD: `a6465c0` on `mvp-0a-foundation-hardening`.
- OpenSpec: no active changes before this planning package.
- Working tree: two pre-existing untracked stage-A reports; preserved.

## Present

- A0/P0 foundation manifests and hash-locked dependencies.
- Hardened `foundation-check` Compose service and Dockerfile.
- Canonical host/container foundation validator and contract, integration, and container suites.
- Archived foundation OpenSpec changes and historical hardening evidence.

## Missing

- Django settings/manage.py/apps/migrations, PostgreSQL and Kafka services.
- DRF endpoints, job registry, UoW, Outbox/Inbox, publisher, worker and Flow.
- React source, generated REST client, AppShell and diagnostics screen.
- OTel/Jaeger, Loki, Prometheus, Grafana, Kafbat, Nginx/TLS/Basic Auth.
- MVP-0 application tests, PoC reports, coverage and QG-3 evidence.

## Evidence risks

- `execution/mvp-0a-foundation-hardening/progress.md` contains contradictory historical PASS/BLOCKED entries.
- `execution/mvp-0/stage-a/progress.md` is stale and still references pre-hardening branch/SHA state.
- Recorded A0 evidence is not evidence of full 0A or MVP-0 acceptance.
- Agent analysis confirms no implementation should start before the per-change G1 and G2 gates.
