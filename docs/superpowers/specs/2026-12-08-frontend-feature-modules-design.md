# Frontend feature modules

## Intent

Reduce the current frontend monolith so UI behavior is easier to change and
review without changing the MVP-0 user experience, REST contracts, styling, or
diagnostic behavior.

## Selected approach

Use feature-first modules. `app/` owns shell and navigation, `features/` owns
health, diagnostics, history, and the backtesting placeholder, and `shared/`
owns API helpers, date/idempotency formatting, and the status badge. The root
entrypoint only mounts the application.

Layer-based global folders were rejected because they scatter feature behavior;
route-only folders were rejected because the system route would remain a large
module. No state-management library or new runtime dependency is needed.

## Constraints

- Preserve existing REST URLs, generated OpenAPI types, polling, retries, and
  accessible labels.
- Preserve the current CSS selectors and visual output unless a selector must
  change to keep behavior identical.
- Keep tests in the existing test file; do not add new test scenarios.
- Verify with the existing frontend format, lint, type, unit, and build checks.
