#!/usr/bin/env bash
set -euo pipefail

project="traiding-mvp0-e2e-${E2E_RUN_ID:-$$}"
export INGRESS_PORT="${INGRESS_PORT:-$((18080 + $$ % 1000))}"

cleanup() {
  docker compose -p "$project" --profile checks down --volumes --remove-orphans
}
trap cleanup EXIT

docker compose -p "$project" --profile checks build backend jobs-publisher jobs-worker frontend e2e-check
docker compose -p "$project" --profile checks up -d --force-recreate backend jobs-publisher jobs-worker frontend ingress
docker compose -p "$project" --profile checks run --rm -T e2e-check npm run test:e2e
