#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
for f in AGENTS.md .agents/PROJECT_CONTEXT.md .codex/config.toml .agents/workflows/implement-mvp.md .agents/workflows/implement-feature.md .agents/workflows/fix-defect.md; do test -s "$f"; done
for cmd in codex openspec git; do command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 1; }; done
codex --version
openspec --version
for cmd in 'new change' 'status' 'instructions' 'validate' 'archive' 'init'; do
  # Intentional word splitting for command names, not user input.
  openspec $cmd --help >/dev/null
done
openspec list --json
for a in spec_analyst code_analyst software_architect backend_developer frontend_developer code_reviewer test_generator docker_expert enhanced_planner; do test -s ".codex/agents/$a.toml"; done
if command -v python3 >/dev/null && python3 -c 'import tomllib' 2>/dev/null; then
 python3 - <<'PYVALID'
import pathlib,tomllib
cfg=tomllib.loads(pathlib.Path('.codex/config.toml').read_text())
assert cfg['agents'].get('max_threads',cfg['agents'].get('max_concurrent_threads_per_session'))==6
assert cfg['agents'].get('max_depth',1)==1
for p in pathlib.Path('.codex/agents').glob('*.toml'):
 d=tomllib.loads(p.read_text()); assert all(isinstance(d.get(k),str) and d[k] for k in ('name','description','developer_instructions')),p
 assert d.get('model') not in ('gpt-5.4','gpt-5.4-mini'), f'Unsupported pinned model: {p}'
print('TOML parse OK; no known incompatible model pins')
PYVALID
else echo 'Optional TOML validation skipped (Python 3.11+ unavailable); no host Python installation required.'; fi
printf 'Static CLI/config preflight complete (not a runtime agent launch check); run .agents/scripts/smoke-openspec.sh and interactive Codex smoke per .agents/README.md.
'
