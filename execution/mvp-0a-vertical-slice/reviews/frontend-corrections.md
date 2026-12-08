# MVP-0A frontend corrections

Date: 2026-12-07

Implemented `id` to `job_id` polling normalization plus a regression assertion. Added Playwright configuration, `test:e2e`, a real root-proxy SUCCESS diagnostic spec, and a pinned Playwright Docker image. The browser spec asserts the returned job ID and checksum `924d68c19e8c2fbfe8db72d7c7093db3c52ce0b136f76e71b3b563360d9326e5` without mocked API responses. The read-only unit runner copies Vitest config into writable `node_modules/.cache` before running. The idempotency fallback now creates standards-shaped UUID v4 values using `crypto.getRandomValues()`.

PASS: native unit (7 tests), typecheck, lint, format, build, `task frontend:unit` (7 tests), `task frontend:e2e` (1 passed, 9.1s), `docker compose config --quiet`, and `git diff --check`.

The earlier 400 (`Idempotency-Key must be a UUID`) was fixed without weakening backend validation; the browser now sends a UUID v4-shaped key and the real E2E flow passes.
