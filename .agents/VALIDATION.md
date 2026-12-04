# Historical packaging validation — 2026-12-04

The results below refer to the original ZIP packaging, not execution of this reorganized GitHub branch. Repeat the preflight and interactive smoke locally after checkout.

## Executed locally during packaging
- PASS: Python tomllib parses .codex/config.toml and the three included custom agent definitions; mandatory fields checked below.
- PASS: Bash syntax (`bash -n`) for all four scripts.
- PASS: all 70 files from the prior product specification archive were copied byte-for-byte, with only the root directory renamed to specification/.
- PASS: ZIP integrity verified after creation.

## Documentation review
- Codex custom agents: project-scoped TOML, required name, description, developer_instructions; model/reasoning and sandbox options. See https://developers.openai.com/codex/multi-agent. Current documentation lists max_threads as a legacy alias for max_concurrent_threads_per_session. The package retains upstream max_threads=6 and max_depth=1; confirm acceptance of the latter on the installed CLI. Parent instructions prohibit recursive spawning regardless.
- AGENTS.md discovery: https://developers.openai.com/codex/guides/agents-md. .agents/PROJECT_CONTEXT.md and .agents/workflows/ are explicitly read by parent; not native executable configuration.
- OpenSpec: init, new change, status, instructions, validate, archive documented at https://github.com/Fission-AI/OpenSpec/blob/main/docs/cli.md. The smoke fixture assumes default spec-driven schema; installed version/schema must be checked before use.
- Upstream library revision: https://github.com/proflead/codex-agents-library/commit/ab1fbbbf45a578b736b83bcd45dbb82bf6b06aaf. Original agent profiles are retrieved at setup, not reconstructed or modified.

## Not executed / blockers
Codex and OpenSpec binaries are not installed in the packaging environment. Direct network access to GitHub failed with DNS resolution error, so the 36 upstream agent files and their license are fetched at installation, and were not locally validated. No authenticated model calls, native subagent spawning, actual OpenSpec CLI lifecycle, or application tests were executed. The package is documentation-compatible by review, not certified against a specific installed version. Run .agents/scripts/setup.sh, .agents/scripts/smoke-openspec.sh, and the interactive Codex smoke in .agents/README.md on the VPS. Treat failure as a blocker, not a reason to bypass a gate.

## Additional implementation choices
New specialist agents inherit the parent model with high reasoning effort; upstream profiles retain their original settings. Suggested Makefile commands and resource caps are provisional until measured/implemented. Product specifications included unchanged, not implemented. Existing project instructions and local agents must be merged deliberately rather than overwritten. For a defect with no changed requirements, an explicit scope approval substitutes for OpenSpec approval, followed by separate plan approval. No automatic push/deployment. Workflow instructions cannot guarantee enforcement of approvals or file isolation by themselves.
