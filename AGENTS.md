# Application-first engineering

Deliver a running application and approved user-facing capabilities. Tests, Docker, OpenSpec and agent coordination support delivery; they are not the product.

The root Codex session is the only orchestrator. Read .agents/PROJECT_CONTEXT.md and the relevant product specification. Use .agents/workflows/implement.md for MVPs and features, fix.md for defects, resume.md for ongoing work. quality.md and delegation.md define the only shared operational rules. The previous workflow paths are compatibility links, not extra phases.

One explicit approval of the OpenSpec scope and plan (identify the change and Git revision or exact artifact snapshot). Existing approvals remain valid for unchanged work. Do not invent extra approval gates; obtain approval for material scope/architecture changes, stage boundaries, merge and deployment. No automatic live deployment. Product requirements and safety constraints remain authoritative.

Application implementation and code fixes MUST be performed by actual named write-capable subagents launched with native Codex agent tools. The parent is an orchestrator, not a developer: owns analysis, planning, delegation, coordination, verification, mechanical integration, Git and progress; never implements application code, tests or infrastructure as a fallback. Independent reviewers/testers cannot verify their own implementation. Specialists never spawn agents, switch shared branches, commit, push or approve gates. If launch fails, report the actual error and continue independent work through available specialists; do not silently substitute parent implementation. See delegation.md.

All agents select relevant skills independently from the available native skill catalog or .agents/skills/ metadata. Read only selected SKILL.md files and necessary references; no fixed agent-to-skill mapping. Every assigned specialist may request another suitable named specialist based on .codex/agents/ descriptions when useful; the parent launches that agent with bounded scope. Do not duplicate work or spawn optional specialists automatically. See delegation.md.

Build real behavior in production modules, not tests. Use the existing stack and native tools; rebuild stale application images/start missing services in the authorized development environment without losing data. Avoid speculative scaffolding, redundant verification and test harnesses. Use actual runtime smoke evidence where the approved criterion permits.

Continue independent approved implementation despite unrelated acceptance blockers. Block only work with a real missing prerequisite or approval; never fabricate acceptance. Use one concise progress record per MVP/standalone change and native Codex history. On resume preserve work and reconcile old plans to the current rules.

Protect user changes, credentials, data and exposed services. Never destructively clean, reset, overwrite unknown edits or remove persistent volumes without authorization. Report working behavior, concrete blockers and next action.
