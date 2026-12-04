#!/usr/bin/env bash
set -euo pipefail
command -v openspec >/dev/null
# Disposable directory, never touches project specifications or Git.
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
openspec init --tools codex
openspec new change smoke-test
openspec status --change smoke-test --json
openspec instructions proposal --change smoke-test --json
cat > openspec/changes/smoke-test/proposal.md <<'EOF'
## Why
Verify the installed CLI in an isolated workspace.
## What Changes
- Add a disposable example capability.
## Capabilities
### New Capabilities
- `smoke`: Verify sample behavior.
### Modified Capabilities
None.
## Impact
Disposable test only.
EOF
cat > openspec/changes/smoke-test/design.md <<'EOF'
## Context
CLI smoke test.
## Goals / Non-Goals
Goal: validate a disposable change. No application changes.
## Decisions
Use an isolated temporary directory.
## Risks / Trade-offs
None for the repository.
EOF
mkdir -p openspec/changes/smoke-test/specs/smoke
cat > openspec/changes/smoke-test/specs/smoke/spec.md <<'EOF'
## ADDED Requirements
### Requirement: Smoke result
The example SHALL report success.
#### Scenario: Example succeeds
- **WHEN** the disposable example runs
- **THEN** the example reports success
EOF
cat > openspec/changes/smoke-test/tasks.md <<'EOF'
## 1. Disposable fixture
- [x] 1.1 Create the smoke fixture
EOF
openspec status --change smoke-test --json
openspec instructions apply --change smoke-test --json
openspec validate smoke-test --type change --strict --no-interactive
openspec archive smoke-test --yes
test -f openspec/specs/smoke/spec.md
printf 'OpenSpec isolated lifecycle smoke PASS (fixture only, no application tests).
'
