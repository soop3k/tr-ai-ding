#!/usr/bin/env bash
# Explicit one-time experiment setup, never called during implementation.
set -euo pipefail
cd "$(dirname "$0")/../.."
for cmd in git codex openspec python3 npm npx omx tmux; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd; see .agents/OMX_EXPERIMENT.md" >&2; exit 1; }
done
case "$(git branch --show-current)" in
  experiment/omx-openspec-skills|omx-trial*) ;;
  *) echo "Use a dedicated OMX experiment branch/worktree." >&2; exit 1 ;;
esac
if [[ -n "$(git status --porcelain)" ]]; then
  echo "Use a clean experimental worktree; preserve existing edits." >&2; exit 1
fi
printf 'Codex: '; codex --version
printf 'OpenSpec: '; openspec --version
printf 'OMX: '; omx --version
# Project scope; preserve project policy through supported AGENTS merge.
omx setup --scope project --merge-agents
# Install full upstream skills using the Codex project discovery directory.
# Sources are intentionally explicit. Review upstream before running this script.
npx skills add vercel-labs/agent-skills --agent codex --skill vercel-react-best-practices --skill vercel-composition-patterns --copy --yes
npx skills add wshobson/agents --agent codex --skill python-code-style --skill python-type-safety --skill python-project-structure --skill python-design-patterns --skill async-python-patterns --skill python-testing-patterns --skill architecture-patterns --skill typescript-advanced-types --copy --yes
npx skills add neversight/learn-skills.dev --agent codex --skill django-developer --copy --yes
if [[ ! -d openspec ]]; then openspec init --tools codex; fi
echo 'Setup finished. Review generated AGENTS.md, .codex configuration, skill files and git diff before starting OMX.'
git status --short
echo 'Run omx doctor, openspec list --json, then OMX_AUTO_UPDATE=0 omx in this worktree.'
