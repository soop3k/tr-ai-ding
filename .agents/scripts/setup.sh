#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
for cmd in git codex openspec; do command -v "$cmd" >/dev/null || { echo "Missing $cmd; see .agents/README.md" >&2; exit 1; }; done
git rev-parse --show-toplevel >/dev/null || { echo 'Initialize Git repository first' >&2; exit 1; }
[[ -f specification/README.md ]] || { echo 'Missing specification index; see specification/README.md' >&2; exit 1; }
bash .agents/scripts/install-agents.sh
# Preserve existing OpenSpec state. Do not auto-update or upgrade.
if [[ ! -d openspec ]]; then openspec init --tools codex; else echo 'Existing openspec directory retained; verify initialization manually.'; fi
bash .agents/scripts/validate.sh
