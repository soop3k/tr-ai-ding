# Multi-agent development framework

This directory is the tool-independent engineering framework. The root README describes the product; specification/ defines requirements, architecture and roadmap. Native Codex discovery still uses .codex/config.toml, .codex/agents/*.toml and root AGENTS.md. Do not move those native files into .agents/.

## Setup (Linux VPS)
From repository root, review git status and existing local profiles. Check `codex --version` and `openspec --version`. If missing, install supported CLI versions using their official instructions (typical npm packages: @openai/codex and @fission-ai/openspec). Do not auto-upgrade an existing installation. Then run:

```bash
bash .agents/scripts/setup.sh
bash .agents/scripts/smoke-openspec.sh
codex
```

Setup fetches original upstream profiles and license locally at the revision in upstream.lock, preserves model settings and rejects conflicting custom files. Three new specialists are checked in. Existing OpenSpec directories are retained. The installer requires GitHub access. Review upstream profiles before trusting the project. Application dependencies are containerized; CLI tools are development tools.

## Interactive smoke
Prompt: Read AGENTS.md and .agents/PROJECT_CONTEXT.md. Spawn spec_analyst and code_analyst in parallel for read-only requirements and existing code analysis. Wait for both, return their names and evidence, do not edit files or spawn grandchildren. Check native session history for two distinct agents and verify clean git status. If a configured model is unavailable, report it and obtain approval before changing original profiles.

## Usage
From repository root, launch Codex and use natural prompts: Implement MVP-0; Implement feature: Job Registry; Fix defect: Duplicate Kafka processing; Resume active workflow. Alternatively give an explicit workflow path, e.g. .agents/workflows/implement-mvp.md. Approve named OpenSpec revisions before plans, then approve named plan revisions separately. Approve merge of exact verified commit SHA separately. No automatic push or deployment.

## Layout
skills/: native reusable Codex skills; preserve existing skill files.
PROJECT_CONTEXT.md: execution-only project settings. workflows/: entrypoints, reusable steps and templates. scripts/: installation and verification. upstream.lock: source revision. VALIDATION.md: historical validation and outstanding runtime checks. ../execution/: progress and evidence. All repository paths in instructions are root-relative unless explicitly indicated.

The native configuration retains upstream max_threads=6 and max_depth=1. Verify installed CLI support; max_threads may be a legacy alias. Markdown instructions do not enforce sandbox isolation or approval gates independently. Dynamic model escalation depends on actual supported capabilities. No separate invocation log. Runtime smoke tests must be run on your VPS.

Sources: https://developers.openai.com/codex/subagents ; https://developers.openai.com/codex/guides/agents-md ; https://github.com/Fission-AI/OpenSpec/blob/main/docs/cli.md ; https://github.com/proflead/codex-agents-library/commit/ab1fbbbf45a578b736b83bcd45dbb82bf6b06aaf
