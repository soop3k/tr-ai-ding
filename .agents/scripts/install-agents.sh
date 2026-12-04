#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
repo=https://github.com/proflead/codex-agents-library.git
revision=ab1fbbbf45a578b736b83bcd45dbb82bf6b06aaf
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
git init -q "$tmp"
git -C "$tmp" fetch --depth=1 "$repo" "$revision"
git -C "$tmp" checkout --detach -q FETCH_HEAD
[[ $(git -C "$tmp" rev-parse HEAD) == "$revision" ]]
shopt -s nullglob
files=("$tmp"/.codex/agents/*.toml)
(( ${#files[@]} > 0 )) || { echo 'No upstream agents found' >&2; exit 1; }
mkdir -p .codex/agents
# Preflight every collision; never overwrite local customizations.
for src in "${files[@]}"; do
  dst=.codex/agents/$(basename "$src")
  case "$(basename "$src")" in
    orchestrator.toml|workflow_manager.toml)
      [[ -s "$dst" ]] || { echo "Missing project-owned advisor: $dst; restore from Git" >&2; exit 1; }
      continue ;;
  esac
  if [[ -e "$dst" ]] && ! cmp -s "$src" "$dst"; then echo "Conflict: $dst; compare manually" >&2; exit 1; fi
done
if [[ -e .codex/UPSTREAM-LICENSE ]] && ! cmp -s "$tmp/LICENSE" .codex/UPSTREAM-LICENSE; then echo 'License collision' >&2; exit 1; fi
for src in "${files[@]}"; do
  case "$(basename "$src")" in orchestrator.toml|workflow_manager.toml) continue ;; esac
  cp -n "$src" .codex/agents/
done
cp -n "$tmp/LICENSE" .codex/UPSTREAM-LICENSE
printf 'Processed %s upstream agent profiles locally from %s
' "${#files[@]}" "$revision"
