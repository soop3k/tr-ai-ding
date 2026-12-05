#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
validator="${repo_root}/scripts/foundation-contract.py"

if [[ ! -f "${validator}" ]]; then
  echo "foundation contract failed: scripts/foundation-contract.py: missing validator" >&2
  exit 1
fi

if python3 "${validator}" --root "${repo_root}"; then
  :
else
  exit "$?"
fi

if compose_json="$(docker compose --project-directory "${repo_root}" \
  --env-file "${repo_root}/.env.example" -f "${repo_root}/compose.yml" \
  --profile '*' config --format json)"; then
  :
else
  echo "foundation contract failed: compose.yml: Docker Compose rendering failed" >&2
  exit 1
fi

if python3 "${validator}" --root "${repo_root}" --compose-json - <<< "${compose_json}"; then
  echo "A0 foundation checks passed"
else
  exit "$?"
fi
