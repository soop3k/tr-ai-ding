#!/usr/bin/env bash
set -euo pipefail

# BDD glue for tests/runtime/features/runtime.feature. The runner deliberately
# owns all Docker resources through one unique Compose project and never uses
# down -v; cleanup removes only resources named by this invocation.
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
work="$(mktemp -d /tmp/traiding-runtime-t4-XXXXXXXX)"
project="t4-runtime-$(basename "$work" | tr '[:upper:]' '[:lower:]')"
port="${T4_INGRESS_PORT:-$((18080 + (BASHPID % 500)))}"
env_file="${work}/.env"
failure_override="${work}/migration-failure.yml"
compose=(docker compose --project-directory "$root" --env-file "$env_file" -p "$project" -f "$root/compose.yml")
failure_project="${project}-migration"
failure_compose=(docker compose --project-directory "$root" --env-file "$env_file" -p "$failure_project" -f "$root/compose.yml" -f "$failure_override")
passed=0

cleanup_migration_project() {
  "${failure_compose[@]}" down --remove-orphans >/dev/null 2>&1 || true
  docker volume ls -q --filter "label=com.docker.compose.project=${failure_project}" \
    | xargs -r docker volume rm >/dev/null 2>&1 || true
}

cleanup() {
  local status=$?
  if (( status != 0 )); then
    print_failure_context
    for log in "$work"/*.log; do
      [[ -f "$log" ]] || continue
      printf '\n--- %s ---\n' "${log##*/}" >&2
      sed -n '1,160p' "$log" >&2
    done
  fi
  "${compose[@]}" down --remove-orphans >/dev/null 2>&1 || true
  docker volume ls -q --filter "label=com.docker.compose.project=${project}" \
    | xargs -r docker volume rm >/dev/null 2>&1 || true
  cleanup_migration_project
  rm -rf -- "$work"
  exit "$status"
}
trap cleanup EXIT INT TERM

print_failure_context() {
  printf '\n--- runtime service failure context ---\n' >&2
  "${compose[@]}" ps >&2 || true
  for service in postgres kafka backend ingress; do
    local container="${project}-${service}-1"
    printf '\n--- %s inspect ---\n' "$service" >&2
    docker inspect --format \
      'status={{.State.Status}} exit={{.State.ExitCode}} started={{.State.StartedAt}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
      "$container" >&2 || true
    printf '\n--- %s logs (last 80 lines) ---\n' "$service" >&2
    "${compose[@]}" logs --no-color --tail=80 "$service" >&2 || true
  done
}

pass() {
  passed=$((passed + 1))
  printf 'PASS %s\n' "$1"
}

if ! docker info >/dev/null 2>&1; then
  echo 'BLOCKED Docker daemon is unavailable; runtime isolation cannot be exercised.' >&2
  exit 2
fi

cp -- "$root/.env.example" "$env_file"
sed -i "s/^COMPOSE_PROJECT_NAME=.*/COMPOSE_PROJECT_NAME=${project}/; s/^INGRESS_PORT=.*/INGRESS_PORT=${port}/" "$env_file"
cat > "$failure_override" <<'YAML'
services:
  backend:
    command: ["/bin/sh", "-c", "echo T4 deliberate migration failure >&2; python manage.py migrate --noinput definitely_missing_app"]
YAML

run_compose() {
  timeout 180s "${compose[@]}" "$@"
}

wait_for_health() {
  local service="$1" deadline=$((SECONDS + 180)) health
  while (( SECONDS < deadline )); do
    health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${project}-${service}-1" 2>/dev/null || true)"
    [[ "$health" == healthy ]] && return 0
    sleep 2
  done
  return 1
}

container_started_at() {
  docker inspect --format '{{.State.StartedAt}}' "${project}-$1-1" 2>/dev/null || true
}

wait_for_post_restart_health() {
  local service="$1" previous_started_at="$2"
  local deadline=$((SECONDS + 180)) started_at health
  while (( SECONDS < deadline )); do
    started_at="$(container_started_at "$service")"
    health="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' \
      "${project}-${service}-1" 2>/dev/null || true)"
    if [[ -n "$started_at" && "$started_at" != "$previous_started_at" && "$health" == healthy \
    ]]; then
      return 0
    fi
    sleep 2
  done
  return 1
}

http_status() {
  curl --silent --show-error --output "$work/response" --write-out '%{http_code}' \
    --max-time 5 "http://127.0.0.1:${port}$1"
}

wait_for_kafka_topic() {
  local create_topic="${1:-false}" deadline=$((SECONDS + 60)) consecutive=0
  while (( SECONDS < deadline )); do
    if [[ "$create_topic" == true ]]; then
      run_compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
        --bootstrap-server localhost:9092 --create --if-not-exists \
        --topic t4-runtime-marker --partitions 1 --replication-factor 1 \
        >/dev/null 2>&1 || true
    fi
    if run_compose exec -T kafka /opt/kafka/bin/kafka-topics.sh \
      --bootstrap-server localhost:9092 --list 2>/dev/null | grep -Fx t4-runtime-marker >/dev/null; then
      consecutive=$((consecutive + 1))
      if (( consecutive >= 3 )); then
        return 0
      fi
    else
      consecutive=0
    fi
    sleep 2
  done
  return 1
}

echo 'A1-BDD-01 starting isolated runtime'
run_compose up -d --build postgres kafka backend ingress >"$work/start.log" 2>&1
for service in postgres kafka backend ingress; do
  wait_for_health "$service" || { cat "$work/start.log" >&2; run_compose ps >&2; exit 1; }
done
pass A1-BDD-01

[[ "$(http_status /health/live)" == 200 ]] || { cat "$work/response" >&2; exit 1; }
[[ "$(http_status /health/ready)" == 200 ]] || { cat "$work/response" >&2; exit 1; }
pass A1-BDD-02

run_compose exec -T postgres sh -ec \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "CREATE TABLE IF NOT EXISTS t4_runtime_marker (id integer primary key); INSERT INTO t4_runtime_marker VALUES (1) ON CONFLICT DO NOTHING;"' \
  >"$work/marker-before.log"
run_compose exec -T kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --if-not-exists --topic t4-runtime-marker --partitions 1 --replication-factor 1 \
  >"$work/topic-before.log"
wait_for_kafka_topic true || { echo 'Kafka marker topic was not observable before restart' >&2; exit 1; }
# Kafka can expose newly created metadata before its KRaft log is flushed to
# the named volume. Keep the restart persistence assertion about durable state.
sleep 10
declare -A started_before_restart=()
for service in postgres kafka backend ingress; do
  started_before_restart[$service]="$(container_started_at "$service")"
  [[ -n "${started_before_restart[$service]}" ]] || {
    echo "could not capture pre-restart start time for $service" >&2
    exit 1
  }
done
run_compose restart postgres kafka backend ingress >"$work/restart.log" 2>&1
for service in postgres kafka backend ingress; do
  wait_for_post_restart_health "$service" "${started_before_restart[$service]}" || {
    cat "$work/restart.log" >&2
    echo "service $service did not report post-restart health" >&2
    exit 1
  }
done
marker_count="$(run_compose exec -T postgres sh -ec 'psql -At -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "SELECT count(*) FROM t4_runtime_marker"')"
[[ "$marker_count" == 1 ]] || { echo "database marker count: $marker_count" >&2; exit 1; }
wait_for_kafka_topic || { echo 'Kafka marker topic was not preserved after restart' >&2; exit 1; }
[[ "$(http_status /health/ready)" == 200 ]] || exit 1
pass A1-BDD-04

python3 - "$work/rendered.json" "$root" "$env_file" "$port" <<'PY'
import json, subprocess, sys
output = subprocess.check_output([
    "docker", "compose", "--project-directory", sys.argv[2], "--env-file",
    sys.argv[3], "-f", sys.argv[2] + "/compose.yml",
    "--profile", "*", "config", "--format", "json",
], text=True)
model = json.loads(output)
published = {name: service.get("ports", []) for name, service in model["services"].items() if service.get("ports")}
if set(published) != {"ingress"}:
    raise SystemExit(f"unexpected host-published services: {sorted(published)}")
if not any(int(entry.get("published", -1)) == int(sys.argv[4]) for entry in published["ingress"]):
    raise SystemExit("configured ingress port is not rendered")
for service in ("postgres", "kafka", "backend"):
    if model["services"][service].get("ports"):
        raise SystemExit(f"internal service publishes a host port: {service}")
print("only ingress publishes the configured host port")
PY
pass A1-BDD-05

run_compose down --remove-orphans >"$work/down.log" 2>&1
"${failure_compose[@]}" up -d postgres kafka backend ingress >"$work/migration-failure.log" 2>&1 || true
sleep 8
backend_state="$(docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "${failure_project}-backend-1")"
[[ "$backend_state" =~ ^exited\ [1-9][0-9]*$ ]] || { cat "$work/migration-failure.log" >&2; echo "$backend_state" >&2; exit 1; }
if "${failure_compose[@]}" ps --status running --services | grep -Fxq ingress; then
  echo 'migration failure unexpectedly allowed ingress to run' >&2
  exit 1
fi
pass A1-BDD-03

# The existing foundation integration suite includes executable negative fixtures
# for missing dependency locks and mutable runtime bases. Run it as the BDD glue
# so A1-BDD-06 exercises the repository's actual validator, not a copied policy.
if bash "$root/tests/foundation/test_foundation_integration.sh" >"$work/contract.log" 2>&1; then
  grep -Fq '41 foundation integration scenarios passed, 0 failed' "$work/contract.log" \
    || { cat "$work/contract.log" >&2; exit 1; }
else
  cat "$work/contract.log" >&2
  exit 1
fi
pass A1-BDD-06

printf 'Runtime BDD scenarios passed: %d/6\n' "$passed"
