#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

"${repo_root}/tests/foundation/test_foundation.sh"
docker compose -f "${repo_root}/compose.yml" config --quiet

echo "A0 foundation checks passed"
