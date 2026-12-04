# Tasks

## 1. Foundation layout and manifests

- [ ] 1.1 Create backend, frontend, and infrastructure roots with minimal declared manifests and lockfiles; verify every expected path exists from a clean checkout.
- [ ] 1.2 Add a secret-free `.env.example` and repository ignore rules for local environment files; verify no secret values are committed.

## 2. Container and quality entry points

- [ ] 2.1 Add the A0 Docker Compose foundation/check service and container build context; verify it does not publish unfinished business or infrastructure services.
- [ ] 2.2 Add deterministic Make/script quality and scaffold-smoke commands; verify the commands fail on an intentionally missing foundation file and pass on the completed scaffold.
- [ ] 2.3 Document the A0 foundation commands and explicit A1 boundary; verify commands are copy-paste runnable from the repository root.

## Workflow follow-up

- Run QG-1 for each task and independent review before accepting task work.
- Run integrated A0 checks, strict OpenSpec validation, and QG-2 before archiving.
- Request explicit merge approval for the verified feature commit SHA; do not push or deploy automatically.
