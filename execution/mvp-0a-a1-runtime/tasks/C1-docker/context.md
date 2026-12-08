# Task Context — C1-docker

Change / correction: `mvp-0a-a1-runtime`, post-QG-2 review correction round 2/5.
Agent / role: `docker_expert`.
Objective: Correct runtime security and service-boundary findings without adding later MVP features.
Base revision: `5c5bbab`.
Allowed paths: `compose.yml`, `.env.example`, `backend/.dockerignore`, `infrastructure/postgres/**`, `infrastructure/kafka/**`, `infrastructure/nginx/**`.
Required changes: remove backend Kafka startup dependency; pin external runtime images by immutable digest; harden or document/test database and broker container exceptions; prevent backend context secret leakage; default ingress binding safely for local-only A1 skeleton.
Forbidden: backend Python source, dependency locks, validator/tests, OpenSpec, execution records, TLS/Basic Auth implementation.
Verification: rendered Compose policy, Docker build/start/readiness/restart, security inspection, runtime BDD suite after handoff.
Stop: report BLOCKED if official images cannot run with the selected hardening or if a later-stage security feature is required.
