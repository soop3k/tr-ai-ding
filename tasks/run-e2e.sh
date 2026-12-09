#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/docker-guard.sh"
guard_acquire
guard_check isolated

# Fresh disposable project; never reuse an existing application's volumes.
project="traiding-e2e-$(cat /proc/sys/kernel/random/uuid)"
export INGRESS_PORT="${INGRESS_PORT:-$((18080 + $$ % 1000))}"

cleanup() {
  local rc=$?
  trap - EXIT
  if ! docker compose -p "$project" --profile checks down --volumes --remove-orphans; then
    echo "E2E cleanup failed for $project; inspect this project before the next test." >&2
    if (( rc == 0 )); then rc=1; fi
  fi
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

docker compose -p "$project" --profile checks build backend jobs-publisher jobs-worker frontend e2e-check
docker compose -p "$project" --profile checks up -d --force-recreate backend jobs-publisher jobs-worker frontend ingress
docker compose -p "$project" --profile checks run --rm -T e2e-check npm run test:e2e
