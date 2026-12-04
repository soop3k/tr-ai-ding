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
# Checked-in profiles are project-owned. Never replace or silently recreate them.
for src in "${files[@]}"; do
  dst=.codex/agents/$(basename "$src")
  [[ -s "$dst" ]] || { echo "Missing project-owned profile: $dst; restore from Git" >&2; exit 1; }
done
if [[ -e .codex/UPSTREAM-LICENSE ]] && ! cmp -s "$tmp/LICENSE" .codex/UPSTREAM-LICENSE; then echo 'License collision' >&2; exit 1; fi
cp -n "$tmp/LICENSE" .codex/UPSTREAM-LICENSE
printf 'Verified %s project-owned profiles against upstream inventory; preserved local definitions\n' "${#files[@]}"
