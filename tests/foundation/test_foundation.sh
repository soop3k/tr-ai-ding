#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"

required_paths=(
  "backend/pyproject.toml"
  "backend/requirements/base.in"
  "backend/requirements/dev.in"
  "backend/requirements/base.txt"
  "backend/requirements/dev.txt"
  "frontend/package.json"
  "frontend/package-lock.json"
  "infrastructure/README.md"
  ".env.example"
  "compose.yml"
  "Makefile"
  "scripts/check-foundation.sh"
)

for path in "${required_paths[@]}"; do
  [[ -e "${repo_root}/${path}" ]] || {
    echo "missing required foundation path: ${path}" >&2
    exit 1
  }
done

grep -q '^CHECK_SERVICE_IMAGE=' "${repo_root}/.env.example"
grep -q '"node_modules/react"' "${repo_root}/frontend/package-lock.json"
! grep -Eq '(^|[[:space:]])latest([[:space:]]|$)' "${repo_root}/backend/requirements/"*.txt
! grep -R -Eq '(/var/run/docker.sock|ports:)' "${repo_root}/compose.yml"

echo "foundation contract passed"
