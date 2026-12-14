#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/docker-guard.sh"
guard_acquire

# Fresh disposable project; never reuse an existing application's volumes.
project="traiding-e2e-$(cat /proc/sys/kernel/random/uuid)"
export INGRESS_PORT="${INGRESS_PORT:-$((18080 + $$ % 1000))}"
# Do not inherit credentials, a database identity, or provider settings from the
# development stack. This runner uses seeded data and performs no vendor smoke.
export POSTGRES_DB=traiding_e2e POSTGRES_USER=traiding_e2e POSTGRES_PASSWORD="$project"
export DJANGO_SECRET_KEY="$project" DJANGO_DEBUG=false DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
export KAFKA_KRAFT_CLUSTER_ID=MkU3OEVBNTcwNTJENDM2Qk
export APCA_API_KEY_ID='' APCA_API_SECRET_KEY='' ALPACA_API_KEY='' ALPACA_API_SECRET=''
export ALPACA_DATA_FEED=iex MARKET_TWELVE_DATA_API_KEY='' TWELVE_DATA_API_KEY=''
export OTEL_ENVIRONMENT=e2e
export OPENAI_API_KEY='' GEMINI_API_KEY='' ANTHROPIC_API_KEY=''
export LLM_ROUTING_CONFIG_FILE='./backend/llm/routes.yaml'
export JOB_DOMAIN_LANES_ENABLED=true
export JOB_LANE_LIMITS_ENABLED=true MARKET_DATA_SHARED_LIMITS=true
# Browser cases share these synthetic providers. Test quota denial separately on PostgreSQL.
export ALPACA_REQUESTS_PER_MINUTE=100 TWELVE_DATA_REQUESTS_PER_MINUTE=100
export ALPACA_REQUEST_CONCURRENCY=4 TWELVE_DATA_REQUEST_CONCURRENCY=4
ai_fixture="${E2E_AI_FIXTURE:-0}"
if [[ "$ai_fixture" == 1 ]]; then
  export OPENAI_API_KEY='disposable-browser-fixture'
  export LLM_ROUTING_CONFIG_FILE='./tests/e2e/ai_routes.yaml'
fi
guard_check isolated

# Docker cannot create a nested volume mountpoint inside a read-only bind.
mkdir -p frontend/node_modules

# Add the fixture only to this Compose invocation, never to the runtime service.
e2e_compose() {
  {
    cat <<EOF
services:
  backend:
    environment:
      E2E_DISPOSABLE_STACK: $project
      E2E_AI_FIXTURE: '$ai_fixture'
    volumes:
      - ./tests/e2e/technical_fixture.py:/app/e2e_technical_fixture.py:ro
    command: ["/bin/sh", "-c", "python manage.py migrate --noinput && exec python -m e2e_technical_fixture"]
EOF
    if [[ "$ai_fixture" == 1 ]]; then
      cat <<EOF
  jobs-worker:
    environment:
      OPENAI_API_KEY: ''
  jobs-analysis-worker:
    environment:
      E2E_DISPOSABLE_STACK: $project
    volumes:
      - ./tests/e2e/ai_worker_fixture.py:/app/e2e_ai_worker_fixture.py:ro
    command: ["python", "-m", "e2e_ai_worker_fixture"]
  e2e-check:
    environment:
      E2E_AI_FIXTURE: '1'
EOF
    fi
  } | docker compose --env-file /dev/null -f compose.yml -f - -p "$project" --profile checks "$@"
}

cleanup() {
  local rc=$?
  trap - EXIT
  if ! e2e_compose down --volumes --remove-orphans; then
    echo "E2E cleanup failed for $project; inspect this project before the next test." >&2
    if (( rc == 0 )); then rc=1; fi
  fi
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

e2e_compose build backend jobs-publisher jobs-worker jobs-market-worker jobs-analysis-worker frontend e2e-check
e2e_compose up -d --force-recreate backend jobs-publisher jobs-worker jobs-market-worker jobs-analysis-worker frontend ingress
e2e_compose run --rm -T e2e-check npm run test:e2e -- "$@"
