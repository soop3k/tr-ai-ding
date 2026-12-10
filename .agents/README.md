# Native OMX + OpenSpec

OMX owns interview, planning, team coordination, review and operational state. OpenSpec owns durable approved change requirements, design, tasks and specification history. The [openspec-omx skill](skills/openspec-omx/SKILL.md) bridges the two without replacing native workflows. See root AGENTS.md for project acceptance, leader boundaries, Docker resource protection and Git publication rules.

## Existing installation

Do not reinstall tools for normal upgrades. Preserve active worker results and local modifications, update the intended checkout safely, and start a fresh OMX session to load changed project guidance. Native roles and installed skills must not be deleted.

## Initial setup (only if needed)

Use an isolated clean checkout outside an active Codex session. Inspect upstream packages and selected skill sources before installing. Use the installed versions' supported commands; review all generated changes, especially AGENTS.md and .codex config. Never weaken security settings, use force flags, publish credentials or overwrite user changes.

```bash
# Install OMX only if it is missing; Codex and OpenSpec must also be installed.
npm install -g oh-my-codex
omx setup --scope project --merge-agents
# Initialize OpenSpec only if the project does not already have openspec/.
# openspec init --tools codex
omx doctor
openspec list --json
```

Install selected reusable upstream skills only when missing, after reviewing their source:
```bash
npx skills add vercel-labs/agent-skills --agent codex --skill vercel-react-best-practices --skill vercel-composition-patterns --copy --yes
npx skills add wshobson/agents --agent codex --skill python-code-style --skill python-type-safety --skill python-project-structure --skill python-design-patterns --skill async-python-patterns --skill python-testing-patterns --skill architecture-patterns --skill typescript-advanced-types --copy --yes
npx skills add ahmetcdincer/django-skills --agent codex --skill django-best-practices --copy --yes
```

Keep full upstream skill folders and existing local technology/UI skills. Workers select applicable skills; no custom agent catalog. No custom installer, checkpoint manager or handoff script is needed. Review git diff and generated files; leave native OMX instructions intact.

## Native OMX / OpenSpec handoff

For a new change, invoke `$openspec-omx` with the requested MVP/feature. Use existing specs as context for native `$deep-interview` and `$ralplan`, then materialize the reviewed outputs through native OpenSpec proposal/artifact guidance. Validate the change and request QG-1 approval. Do not invoke independent OpenSpec explore/apply workflows. For existing approved changes, skip interview/planning and resume native Team execution.

Read pending tasks directly from OpenSpec when needed:
```bash
openspec list --json
openspec instructions apply --change <change-id> --json
openspec validate <change-id> --strict
```
No extra task ledger or orchestration. After QG-2 and explicit final QG-3 approval, use native sync/archive, commit, push and create/reuse a PR. See root AGENTS.md and the integration skill.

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

