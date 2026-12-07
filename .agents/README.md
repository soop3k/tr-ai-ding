# Multi-agent development framework

This directory is the tool-independent engineering framework. The root README describes the product; specification/ defines requirements, architecture and roadmap. Native Codex discovery still uses .codex/config.toml, .codex/agents/*.toml and root AGENTS.md. Do not move those native files into .agents/.

## Setup (Linux VPS)
From repository root, review git status and existing local profiles. Check `codex --version` and `openspec --version`. If missing, install supported CLI versions using their official instructions (typical npm packages: @openai/codex and @fission-ai/openspec). Do not auto-upgrade an existing installation. Then run:

```bash
bash .agents/scripts/setup.sh
bash .agents/scripts/smoke-openspec.sh
codex
```

Setup verifies the checked-in project-owned profiles against the pinned upstream inventory and copies the upstream license if missing. It never replaces profiles or recreates missing ones. Restore missing profiles from Git. Specialists inherit the active compatible parent model and retain role-specific reasoning effort; parent defaults to medium effort. Architecture, complex analysis and debugging may use high effort; code/security reviewers default to medium; documentation defaults to low. Routine implementation and coordination use medium. Existing OpenSpec directories are retained. The installer requires GitHub access. Review upstream profiles before trusting the project. Application dependencies are containerized; CLI tools are development tools.

## Interactive smoke
Prompt: Read AGENTS.md and .agents/PROJECT_CONTEXT.md. Spawn spec_analyst and code_analyst in parallel for read-only requirements and existing code analysis. Wait for both, return their names and evidence, do not edit files or spawn grandchildren. Check native session history for two distinct agents and verify clean git status. Do not use a full-history fork for named specialists. Confirm both actually return results. If a model is unavailable, resolve the configuration or block; do not silently substitute parent execution. See workflows/shared/preflight.md.

## Usage
From repository root, launch Codex and use natural prompts: Implement MVP-0; Implement feature: Job Registry; Fix defect: Duplicate Kafka processing; Resume active workflow. Alternatively give an explicit workflow path, e.g. .agents/workflows/implement-mvp.md. Approve exact OpenSpec and plan revisions together in FAST/STANDARD when permitted; STRICT uses separate approval. Approve merge of exact verified commit SHA separately. No automatic push or deployment.

## Coordination roles
The parent Codex session is the sole execution orchestrator. Optionally request `orchestrator` for cross-workstream coordination advice and specialist selection; request `workflow_manager` for dependency DAGs, parallelism, handoffs, retry and recovery design. Both return read-only recommendations, not executable delegation. Role-specific reasoning settings are retained; model inherited from parent. The installer never replaces project-owned profiles.

## Debug and recovery
Use native Codex session history to verify role launches, actual results and gate decisions. Keep raw logs outside Git. For A0 already archived without independent reviewers or required Docker build, treat QG-2 as BLOCKED and reconcile via shared/resume.md before A1. Do not delete/rewrite archived evidence or uncommitted application work.

## Layout
skills/: native reusable Codex skills; preserve existing skill files.
PROJECT_CONTEXT.md: execution-only project settings. workflows/: entrypoints, reusable steps and templates. scripts/: installation and verification. ../execution/: progress and evidence. All repository paths in instructions are root-relative unless explicitly indicated.

The native configuration retains upstream max_threads=6 and max_depth=1. Verify installed CLI support; max_threads may be a legacy alias. Markdown instructions do not enforce sandbox isolation or approval gates independently. Dynamic escalation after repeated failed verification depends on actual supported capabilities; mode budgets are 2/3/5 with absolute ceiling five. See workflows/shared/feedback-loop.md. No separate invocation log. Runtime smoke tests must be run on your VPS.

Sources: https://developers.openai.com/codex/subagents ; https://developers.openai.com/codex/guides/agents-md ; https://github.com/Fission-AI/OpenSpec/blob/main/docs/cli.md ; https://github.com/proflead/codex-agents-library/commit/ab1fbbbf45a578b736b83bcd45dbb82bf6b06aaf

## Risk-based reviews
See workflows/shared/review-policy.md. Independent reviewers distinguish severity from gate disposition, route findings by specialty and use targeted re-review with valid baseline evidence. Mandatory checks remain; correction budgets depend on execution mode. No non-blocking suggestion automatically creates a correction round.

## Lean v2
Default FAST for all MVPs and features, risk-based escalation to STANDARD/STRICT. See workflows/shared/execution-mode.md. Avoid duplicate analysis and agent microtasks. Existing application acceptance criteria, required tests, stage approvals and merge approval remain.
