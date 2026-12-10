# Experiment: Oh My Codex + OpenSpec + upstream skills

## What changes
- Native OMX owns interview, planning, review and coordination. Actual OMX Team is required for application implementation, including a single worker. The leader does not implement application code. The former custom workflow, templates, custom validators and planning/orchestration profiles have been removed. Only native OMX coordinates execution; compatibility redirects have no operational logic.
- OpenSpec and approved product specs remain authoritative. Materialize reviewed native OMX planning output into OpenSpec before QG-1; no duplicate discovery or planning. Keep approved requirements, tests and review.
- Use only the installed OMX Team roles. The former 34 project-specific specialist TOMLs are retired; keep native OMX-managed roles and native configuration. Specify specialist responsibilities in task handoffs; workers discover and load relevant technology skills. Do not duplicate backend/Python work. Independent owners can request help through the leader.
- Install full upstream skill folders (including references) rather than hand-written summaries. Codex chooses relevant skills by metadata. React rules are applicable to React/Vite; skip Next.js-only rules.

## Setup on a separate Linux VPS worktree

After adoption on main, the same installer supports main and mvp-* branches. For a new MVP, follow the project Git policy and start from the accepted, merged predecessor. Use a clean checkout for first setup, or explicitly resume expected setup modifications. Do not initialize a second competing runtime.
Run outside the active Codex session, with a clean experiment worktree. Never switch/reset the active implementation checkout.
```bash
git fetch origin
git worktree add -b omx-trial ../traiding-omx origin/main
cd ../traiding-omx
# Inspect upstream packages and selected skill sources before installing.
npm install -g oh-my-codex
bash .agents/scripts/setup-omx-experiment.sh
```
The script requires installed Codex, OpenSpec, Python 3, npm/npx, git, tmux and flock (normally provided by util-linux on Linux). It does not install system packages, change host permissions, start Docker, deploy, push or modify another checkout. Project-scoped OMX setup can modify AGENTS.md, .codex config and generated native agent/skill files. Review git diff and generated files before running the experiment; do not commit credentials, runtime state, caches or raw session logs. No --force or --madmax. Do not weaken existing approval/sandbox settings. Upstream packages and skills are third-party code/instructions; review before execution. Installer versions are not pinned in this experiment; record actual versions and installed skill lock if produced before adoption.

## Resume or restart setup

Run the same installer again after an interrupted or failed stage:
```bash
bash .agents/scripts/setup-omx-experiment.sh
```
Successful stages (OMX, Vercel, wshobson, Django Best Practices, OpenSpec) have per-worktree checkpoints stored in the worktree Git directory. A failed/interrupted stage is not marked complete. The installer skips completed stages and retries the failed stage, not individual skills within that stage. Checkpoints are not committed and survive normal checkout updates.

If an older installer was interrupted before checkpoints existed, inspect `git status` and `git diff`, then explicitly resume:
```bash
bash .agents/scripts/setup-omx-experiment.sh --resume
```
Without existing checkpoints, all stages are rerun because previous success cannot be established. The supported OMX merge setup and skill installation commands are used again; inspect generated configuration afterwards.

To run all stages again:
```bash
bash .agents/scripts/setup-omx-experiment.sh --restart
```
Restart removes only setup checkpoints, not the checkout, installed files, OpenSpec history or application data. It repeats upstream install/setup operations, which may update their generated files. Use outside a running Codex/OMX session after reviewing local changes. Do not reset or clean the checkout. Concurrent installer runs in the same worktree are rejected.

## Migration from the former custom agent catalog

Apply the framework PR to the intended checkout after preserving and integrating active worker results. Restart the leader session so it loads the current AGENTS.md and integration skill. Git removes only the 34 tracked legacy profile files when integrating this change; no installer action deletes an agent directory. Do not delete `.codex/agents/` wholesale: locally generated OMX roles, unrelated user profiles and global Codex configuration may be present. Review local modifications and stale copies individually; do not reset or discard them. Normal upgrades do not require reinstalling skills or OMX. If native roles are actually missing, inspect the installed version and use its supported project setup after reviewing any generated instruction changes. Recheck that setup has not replaced the project policy. Verify a real Team worker launches, reads the applicable project/skill instructions and returns its result before using the workflow for further implementation. A generic executor with an appropriate specialist handoff is valid; installed skills alone do not prove their use.

## Skill sources
- [Vercel agent-skills](https://github.com/vercel-labs/agent-skills): vercel-react-best-practices, vercel-composition-patterns.
- [wshobson/agents](https://github.com/wshobson/agents): python-code-style, python-type-safety, python-project-structure, python-design-patterns, async-python-patterns, python-testing-patterns, architecture-patterns, typescript-advanced-types.
- [Django Best Practices](https://github.com/ahmetcdincer/django-skills): django-best-practices, covering Django ORM, DRF, query optimization, transactions and migrations. Replaces the large NeverSight skill collection; inspect before using.
- Existing UI/UX, CrewAI and FastStream knowledge stays. No additional unverified third-party skill is required. Review skill contents for compatibility; skills do not override product scope or authorize package/architecture changes.

## Native OMX / OpenSpec handoff

For a new change, invoke `$openspec-omx` with the requested MVP/feature. Use existing specs as context for native `$deep-interview` and `$ralplan`, then materialize the reviewed outputs through native OpenSpec proposal/artifact guidance. Validate the change and request QG-1 approval. Do not invoke independent OpenSpec explore/apply workflows. For existing approved changes, skip interview/planning and resume native Team execution.

Read pending tasks directly from OpenSpec when needed:
```bash
openspec list --json
openspec instructions apply --change <change-id> --json
openspec validate <change-id> --strict
```
The legacy read-only helper remains optional. No extra task ledger or orchestration. After QG-2 and explicit final QG-3 approval, use native sync/archive, commit, push and create/reuse a PR. See root AGENTS.md and the integration skill.

## Launch and evaluate
```bash
omx doctor
openspec list --json
OMX_AUTO_UPDATE=0 omx
```
In a new session verify skill discovery and the installed native roles. Use a small authorized real feature in an isolated worktree. Confirm:
- Existing requirements inform native interview; there is no second interview or independent planning pass.
- Native plan/review artifacts remain intact; OpenSpec proposal, design, tasks and capability deltas match the reviewed plan. Stop at QG-1 until explicitly approved.
- Actual OMX Team workers implement, leader does not edit application code; normal default up to three workers on the VPS, maximum six only within resource and runtime limits. Observe native status/HUD and verify actual skill use.
- Independent review and required tests produce actual evidence; resume does not reopen approved work or mark unverified tasks complete.
- Final acceptance triggers native OpenSpec sync/archive and one PR; no automatic merge.

The trial has no live secrets or database by default. Follow root AGENTS.md and tasks/README.md for the single-stack Docker guard; never stop unrelated services or run destructive tests against development data. Do not modify native tool skills or configuration to simulate a successful smoke test. Report actual version or runtime incompatibilities.

Upstream references: https://github.com/Yeachan-Heo/oh-my-codex ; https://github.com/Fission-AI/OpenSpec ; https://github.com/vercel-labs/skills
