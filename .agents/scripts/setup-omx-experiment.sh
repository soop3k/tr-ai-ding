#!/usr/bin/env bash
# Explicit resumable experiment setup. Never called during implementation.
set -euo pipefail
cd "$(dirname "$0")/../.."

mode=auto
case "${1:-}" in
  "") ;;
  --resume) mode=resume ;;
  --restart) mode=restart ;;
  -h|--help)
    echo "Usage: $0 [--resume|--restart]"
    echo "Default: resume saved stages; require a clean checkout for first run."
    echo "--resume: allow an already modified project checkout (including older interrupted setup)."
    echo "--restart: discard setup checkpoints and rerun all stages; preserve files and data."
    exit 0 ;;
  *) echo "Unknown option: $1" >&2; exit 2 ;;
esac
if (( $# > 1 )); then echo "Specify only one option." >&2; exit 2; fi

for cmd in git codex openspec python3 npm npx omx tmux flock; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd; see .agents/OMX_EXPERIMENT.md" >&2; exit 1; }
done
case "$(git branch --show-current)" in
  main|mvp-*|experiment/omx-openspec-skills|omx-trial*) ;;
  *) echo "Use main, a dedicated MVP branch, or an OMX trial worktree." >&2; exit 1 ;;
esac

# Per-worktree checkpoints outside the tracked checkout and OMX's managed state.
state="$(git rev-parse --absolute-git-dir)/omx-experiment-setup"
mkdir -p "$state"
exec 9>"$state/lock"
flock -n 9 || { echo "Setup is already running in this worktree." >&2; exit 1; }

if [[ -n "$(git status --porcelain)" ]]; then
  if [[ "$mode" == auto && ! -f "$state/started" ]]; then
    echo "Modified checkout without setup checkpoints. Review git status/diff, then use --resume if these are expected setup changes." >&2
    exit 1
  fi
  echo "Continuing in a modified experiment checkout. Preserve existing work; review generated file changes."
fi

if [[ "$mode" == restart ]]; then
  echo "Restarting all setup stages (no checkout reset or removal of installed files)."
  rm -f -- "$state"/{omx,vercel,wshobson,django-best-practices,openspec}.done
elif [[ "$mode" == resume && ! -f "$state/started" ]]; then
  echo "No previous checkpoints (possibly an older installer). Re-running setup safely without resetting the checkout."
fi
touch "$state/started"

trap 'echo "Setup interrupted. Run the same script to resume." >&2; exit 130' INT
trap 'echo "Setup terminated. Run the same script to resume." >&2; exit 143' TERM

run_step() {
  local name="$1" rc
  shift
  if [[ -f "$state/$name.done" ]]; then
    printf '[SKIP] %s (previously completed)\n' "$name"
    return 0
  fi
  printf '[RUN] %s\n' "$name"
  if "$@"; then
    touch "$state/$name.done"
    printf '[DONE] %s\n' "$name"
  else
    rc=$?
    printf '[FAILED] %s (exit %s). Run the script again to resume.\n' "$name" "$rc" >&2
    return "$rc"
  fi
}

ensure_openspec() {
  if [[ -d openspec ]]; then
    echo "Existing OpenSpec directory retained."
  else
    openspec init --tools codex
  fi
}

printf 'Codex: '; codex --version
printf 'OpenSpec: '; openspec --version
printf 'OMX: '; omx --version

# Explicit upstream sources; review before execution. No force flags.
run_step omx omx setup --scope project --merge-agents
run_step vercel npx skills add vercel-labs/agent-skills --agent codex --skill vercel-react-best-practices --skill vercel-composition-patterns --copy --yes
run_step wshobson npx skills add wshobson/agents --agent codex --skill python-code-style --skill python-type-safety --skill python-project-structure --skill python-design-patterns --skill async-python-patterns --skill python-testing-patterns --skill architecture-patterns --skill typescript-advanced-types --copy --yes
run_step django-best-practices npx skills add ahmetcdincer/django-skills --agent codex --skill django-best-practices --copy --yes
run_step openspec ensure_openspec

echo 'Setup finished. Review generated AGENTS.md, .codex configuration, skill files and git diff before starting OMX.'
git status --short
echo 'Run omx doctor, openspec list --json, then OMX_AUTO_UPDATE=0 omx in this worktree.'
