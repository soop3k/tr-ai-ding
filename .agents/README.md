# Application-first multi-agent framework 2.0

Start Codex from the repository root. Read AGENTS.md, PROJECT_CONTEXT.md and the five files in [workflows](workflows/README.md). The root session orchestrates; native specialists in .codex/agents implement and review scoped tasks. Skills are optional reusable capabilities, not workflow requirements.

## Setup
Use supported installed Codex and OpenSpec versions. For a new environment only, run `bash .agents/scripts/setup.sh` (preserves profiles and existing OpenSpec). Optional CLI smoke: `bash .agents/scripts/smoke-openspec.sh`. These scripts are setup checks, not feature gates. No reinstall or smoke on every task.

## Usage
Ask "Implement MVP-0", "Implement feature X", "Fix defect X", or "Resume current work". Approve one OpenSpec scope and plan per change (Git revision or exact snapshot); approve material changes, stage acceptance, merge and deployment separately when needed. Use one progress record and native Codex history. No unattended scheduler.

Framework 2.0 supersedes the old mode and gate process. Existing approvals and completed work are preserved. Optional old paths redirect to the current instructions. Product specifications and mandatory tests remain. Each new MVP starts on a dedicated branch from current main containing the merged predecessor. Final MVP acceptance triggers commit and push to that branch, with no second confirmation. Merge and deployment still need separate approval. Actual running behavior is the deliverable.
