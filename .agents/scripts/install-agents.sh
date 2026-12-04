#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
repo=$(sed -n 's/^repository=//p' .agents/upstream.lock)
revision=$(sed -n 's/^commit=//p' .agents/upstream.lock)
[[ "$repo" == https://github.com/proflead/codex-agents-library.git && "$revision" =~ ^[0-9a-f]{40}$ ]] || { echo "Invalid upstream lock" >&2; exit 1; }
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
  if [[ -e "$dst" ]] && ! cmp -s "$src" "$dst"; then echo "Conflict: $dst; compare manually" >&2; exit 1; fi
done
if [[ -e .codex/UPSTREAM-LICENSE ]] && ! cmp -s "$tmp/LICENSE" .codex/UPSTREAM-LICENSE; then echo 'License collision' >&2; exit 1; fi
for src in "${files[@]}"; do cp -n "$src" .codex/agents/; done
cp -n "$tmp/LICENSE" .codex/UPSTREAM-LICENSE
printf 'Installed %s upstream agents locally from %s
' "${#files[@]}" "$revision"
