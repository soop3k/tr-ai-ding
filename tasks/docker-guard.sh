#!/usr/bin/env bash
# Shared by all worktrees of the same Linux user. No Docker resources are removed.
guard_acquire() {
  local dir="/tmp/traiding-docker-${UID}"
  if ! mkdir -m 700 "$dir" 2>/dev/null; then
    [[ -d "$dir" && -O "$dir" && ! -L "$dir" ]] || {
      echo "Unsafe Docker lock directory: $dir" >&2; return 1;
    }
  fi
  exec 9>"$dir/host.lock"
  flock -n 9 || {
    echo "Another tr[A]d[I]ng Docker operation is active. Coordinate with the leader; do not retry in parallel." >&2
    return 1
  }
}

guard_check() {
  local mode="$1" project="" cwd rows name directory service available minimum testcontainers
  cwd="$(pwd -P)"
  case "$mode" in
    shared|runtime|stop|isolated)
      project="$(docker compose config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["name"])')"
      case "$project" in traiding*|tr-ai-ding*) ;; *) echo "Use a traiding-prefixed Compose project name." >&2; return 1;; esac
      ;;
    *) echo "Unknown Docker guard mode: $mode" >&2; return 2;;
  esac
  rows="$(docker ps --filter label=com.docker.compose.project --format '{{.Label "com.docker.compose.project"}}|{{.Label "com.docker.compose.project.working_dir"}}|{{.Label "com.docker.compose.service"}}')"
  while IFS='|' read -r name directory service; do
    case "$name" in traiding*|tr-ai-ding*) ;; *) continue;; esac
    if [[ "$mode" == stop && "$name" != "$project" ]]; then continue; fi
    if [[ "$mode" == isolated || "$name" != "$project" || "$directory" != "$cwd" ]]; then
      echo "Docker operation refused: active project $name ($directory). Leader must finish or explicitly stop it first; other services are untouched." >&2
      return 1
    fi
  done <<< "$rows"

  if [[ "$mode" == runtime || "$mode" == isolated ]]; then
    testcontainers="$(docker ps -q --filter label=org.testcontainers)"
    if [[ -n "$testcontainers" ]]; then
      echo "Active Testcontainers resources detected. Inspect the owning test before starting a stack." >&2
      return 1
    fi
    minimum="${TRAIDING_MIN_AVAILABLE_MIB:-2048}"
    [[ "$minimum" =~ ^[0-9]+$ ]] || { echo "Invalid TRAIDING_MIN_AVAILABLE_MIB" >&2; return 2; }
    available="$(awk '/^MemAvailable:/ {print int($2/1024); exit}' /proc/meminfo)"
    [[ "$available" =~ ^[0-9]+$ ]] || { echo "Cannot determine available host RAM." >&2; return 1; }
    if (( available < minimum )); then
      echo "Insufficient available RAM: ${available} MiB; need ${minimum} MiB. Stop unused application resources first." >&2
      return 1
    fi
  fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  set -euo pipefail
  mode="${1:?Usage: docker-guard.sh MODE COMMAND [ARGS...]}"
  shift
  (( $# > 0 )) || exit 2
  guard_acquire
  guard_check "$mode"
  "$@"
fi
