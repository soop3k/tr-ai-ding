# SEC-007 image provenance result

Revision checked: `eea80bbb94b3f8f6436bfe9f37c46d5ca0cc59e2` (workspace remains uncommitted).

Pinned approved base images:

- Jaeger `jaegertracing/all-in-one:1.62.0@sha256:836e9b69c88afbedf7683ea7162e179de63b1f981662e83f5ebb68badadc710f`
- Node `node:22-alpine@sha256:4e5e4d771c83a7427bf92fa7706b43a3bb0e0374ff2583319a4af2e46e05e694`
- Nginx `nginx:1.27.3-alpine@sha256:814a8e88df978ade80e584cc5b333144b9372a8e3c98872d07137dbf3b44d0e4`
- Playwright `mcr.microsoft.com/playwright:v1.49.1-noble@sha256:70e367e0cbf60340a5b5fd562f6247a34eb3196efab9f88a3dd56482d9fe09d2`

Native Docker evidence:

- `docker pull node:22-alpine` — exit 0; resolved `sha256:4e5e4d771c83a7427bf92fa7706b43a3bb0e0374ff2583319a4af2e46e05e694`.
- `docker pull mcr.microsoft.com/playwright:v1.49.1-noble` — exit 0; resolved `sha256:70e367e0cbf60340a5b5fd562f6247a34eb3196efab9f88a3dd56482d9fe09d2`.
- `docker image inspect` for all four digest-qualified references — exit 0; each RepoDigest matched the pinned digest above.
- `docker compose config --quiet` — exit 0.
- `docker compose --profile checks build frontend frontend-check e2e-check` — exit 0. Production frontend TypeScript/Vite build, check image, and Playwright v1.49.1 E2E image all built successfully.

No mutable Jaeger, frontend build/check, or E2E base image reference remains in the owned files. Unrelated existing workspace changes were preserved.
