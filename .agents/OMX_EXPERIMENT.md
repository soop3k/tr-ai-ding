# Experiment: Oh My Codex + OpenSpec + upstream skills

## What changes
- OMX coordinates native Codex agents and optional tmux-based teams. Do not run the old custom workflow in parallel.
- OpenSpec and approved product specs remain authoritative. No new planning or approval gates. Keep approved requirements, tests and review.
- Use the existing specialist TOMLs if compatible; OMX setup adds its own native roles. Verify discovery and choose appropriate roles by description. Do not duplicate backend/Python work. Independent owners can request help through the leader.
- Install full upstream skill folders (including references) rather than hand-written summaries. Codex chooses relevant skills by metadata. React rules are applicable to React/Vite; skip Next.js-only rules.

## Setup on a separate Linux VPS worktree
Run outside the active Codex session, with a clean experiment worktree. Never switch/reset the active implementation checkout.
```bash
git fetch origin
git worktree add -b omx-trial ../traiding-omx origin/experiment/omx-openspec-skills
cd ../traiding-omx
# Inspect upstream packages and selected skill sources before installing.
npm install -g oh-my-codex
bash .agents/scripts/setup-omx-experiment.sh
```
The script requires installed Codex, OpenSpec, npm/npx, git and tmux. It does not install system packages, change host permissions, start Docker, deploy, push or modify another checkout. Project-scoped OMX setup can modify AGENTS.md, .codex config and generated native agent/skill files. Review git diff and generated files before running the experiment; do not commit credentials, runtime state, caches or raw session logs. No --force or --madmax. Do not weaken existing approval/sandbox settings. Upstream packages and skills are third-party code/instructions; review before execution. Installer versions are not pinned in this experiment; record actual versions and installed skill lock if produced before adoption.

## Skill sources
- [Vercel agent-skills](https://github.com/vercel-labs/agent-skills): vercel-react-best-practices, vercel-composition-patterns.
- [wshobson/agents](https://github.com/wshobson/agents): python-code-style, python-type-safety, python-project-structure, python-design-patterns, async-python-patterns, python-testing-patterns, architecture-patterns, typescript-advanced-types.
- [Django developer](https://www.skills.sh/neversight/learn-skills.dev/django-developer): ORM, DRF, query optimization and migrations; community source, inspect before using.
- Existing UI/UX, CrewAI and FastStream knowledge stays. No additional unverified third-party skill is required. Review skill contents for compatibility; skills do not override product scope or authorize package/architecture changes.

## Launch and evaluate
```bash
omx doctor
openspec list --json
OMX_AUTO_UPDATE=0 omx
```
Inside a new session, check skill discovery (native /skills if available) and actual agent roster. If project-scoped CODEX_HOME is required, follow the installed OMX version's setup output and upstream guide. Use a small approved real MVP slice, not new scaffolding. First try native OMX/Codex delegation, with independent backend/frontend/verification work if the task supports it. Request concrete support dynamically (e.g. complex Python algorithm or ORM performance) rather than launching every agent. For durable team coordination use a dedicated tmux window and the installed version's Team commands, e.g. `omx team 3:executor "Implement the already approved independent task bundles; preserve scope and report actual results"`. Use `omx team status <team-name>` to observe workers; do not start a competing team for the same files. No forced fan-out on a truly indivisible task.

Success: actual agent launches and separate results, appropriate skill selection, executable application changes, independent review, reasonable context/time, no redundant setup loops. Check native status/history and git diff; do not create a custom telemetry/evidence harness. If an agent or skill is unavailable, inspect the real error and installed configuration. A skill catalog does not guarantee automatic invocation or a team split; evaluate actual behavior.

The trial worktree has no live secrets or database by default. Use authorized isolated test services and approved credentials only when needed. The leader alone uses guarded Taskfile Docker commands; never start a second application stack even on different ports. Stop the development stack explicitly before isolated tests, retain volumes, keep Guacamole running. See tasks/README.md. Do not use production data. Compare results with current framework before deciding to adopt. Keep experiment branch separate; no automatic main merge.

Upstream references: https://github.com/Yeachan-Heo/oh-my-codex ; https://github.com/vercel-labs/skills/blob/main/docs/commands.md ; https://github.com/vercel-labs/skills/blob/main/docs/agents.md
