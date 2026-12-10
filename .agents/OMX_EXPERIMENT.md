# Experiment: Oh My Codex + OpenSpec + upstream skills

## What changes
- OMX Team is the sole execution mechanism for substantive work, including a single worker. The leader does not implement or launch native subagents. The former custom workflow, templates, custom validators and planning/orchestration profiles have been removed. Only native OMX coordinates execution; compatibility redirects have no operational logic.
- OpenSpec and approved product specs remain authoritative. No new planning or approval gates. Keep approved requirements, tests and review.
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

## OpenSpec handoff (implemented)

In OMX use `$openspec-omx Implement MVP-1A according to the approved specification` or ask to resume an existing change. The leader uses the native OpenSpec planning workflow only if needed, requests one scope/plan approval, then reads the live apply data:

```bash
python3 .agents/scripts/openspec-omx.py <change-id>
python3 .agents/scripts/openspec-omx.py <change-id> --task <native-id>
```

The first command exposes the real remaining tasks and context; the second scopes a handoff to selected incomplete task IDs. The helper is read-only, exits on blocked state or invalid IDs, and never starts work or marks completion. OMX Team executes every substantive bundle, including one-worker tasks. The leader checks results and alone updates tasks.md. Re-read apply data on resume. No second plan, copied task ledger or automatic archive. The leader may create reviewed local WIP checkpoints of approved work before Team launches without publishing them or marking unfinished tasks complete. Preserve unrelated edits and secrets; no blanket staging, stash/reset/clean or premature push. Reclaim finished legacy native agent threads after collecting their results; release completed Teams only after preserving their work. Reuse suitable idle workers and retain the three-worker limit. See AGENTS.md and the integration skill for the recovery rules. Final explicit full-MVP acceptance triggers commit, non-force push and creation or reuse of a ready-for-review PR from the current MVP branch to main; report the verified link and head SHA. Merge/deployment remain separately approved. The leader must not directly edit application files, even for small fixes. See `.agents/skills/openspec-omx/SKILL.md` for the precise integration. Run from a checkout with the active approved change available. The installed OpenSpec version must expose native apply JSON; Python 3 is required for the helper.

## Launch and evaluate
```bash
omx doctor
openspec list --json
OMX_AUTO_UPDATE=0 omx
```
Inside a new session, check skill discovery (native /skills if available) and actual agent roster. If project-scoped CODEX_HOME is required, follow the installed OMX version's setup output and upstream guide. Use a small approved real MVP slice, not new scaffolding. Use OMX Team for every substantive OpenSpec bundle, with at most three concurrent workers initially across active teams (including requested specialists); reduce concurrency under memory pressure. Request concrete support dynamically (e.g. complex Python algorithm or ORM performance) rather than launching every agent. Use the installed Team skill or Team command with the specific approved OpenSpec IDs, handoff and nonoverlapping bundles; follow the integration skill. Observe actual workers with `omx team status <team-name>` and `omx hud --watch` in another terminal. Do not start a competing team for the same files. Use one Team worker for an indivisible task. Recover actual Team launch errors or report the blocker; never spawn native subagents as fallback.

Success: actual agent launches and separate results, appropriate skill selection, executable application changes, independent review, reasonable context/time, no redundant setup loops. Check native status/history and git diff; do not create a custom telemetry/evidence harness. If an agent or skill is unavailable, inspect the real error and installed configuration. A skill catalog does not guarantee automatic invocation or a team split; evaluate actual behavior.

The trial worktree has no live secrets or database by default. Use authorized isolated test services and approved credentials only when needed. The leader alone uses guarded Taskfile Docker commands; never start a second application stack even on different ports. Stop the development stack explicitly before isolated tests, retain volumes, keep Guacamole running. See tasks/README.md. Do not use production data. Keep existing user work and approved MVP scope intact. Framework PR merge and deployment require explicit approval.

Upstream references: https://github.com/Yeachan-Heo/oh-my-codex ; https://github.com/vercel-labs/skills/blob/main/docs/commands.md ; https://github.com/vercel-labs/skills/blob/main/docs/agents.md
