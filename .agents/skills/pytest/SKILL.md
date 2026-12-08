---
name: pytest
description: "Create focused Python unit and integration regression tests."
---
# pytest

Use existing pytest configuration and fixtures. Test production behavior, not fixture implementations; cover relevant happy path and failure invariants. Isolate external dependencies only for unit tests; use real required boundaries for integration. Prefer parametrization where meaningful. Do not duplicate passing evidence, test vendor internals or add tests solely for counts. Keep approved coverage and required checks; use actual runner results.

Follow AGENTS.md, the approved product scope and existing repository conventions. This skill adds no gates, mandatory scenarios, dependencies or architecture changes.
