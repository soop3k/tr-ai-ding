# Application-first engineering

Deliver a running application and approved user-facing capabilities. Tests, Docker, OpenSpec and agent coordination support delivery; they are not the product.

The root Codex session is the only orchestrator. Read .agents/PROJECT_CONTEXT.md and the relevant product specification. Use .agents/workflows/implement.md for MVPs and features, fix.md for defects, resume.md for ongoing work. quality.md and delegation.md define the only shared operational rules. The previous workflow paths are compatibility links, not extra phases.

One explicit approval of the OpenSpec scope and plan (identify the change and Git revision or exact artifact snapshot). Existing approvals remain valid for unchanged work. Do not invent extra approval gates; obtain approval for material scope/architecture changes, stage boundaries, merge and deployment. No automatic live deployment. Product requirements and safety constraints remain authoritative.

Delegate coherent tasks to available named specialists; independent reviewers/testers cannot verify their own implementation. Specialists never spawn agents, switch shared branches, commit, push or approve gates. Parent owns Git, integration and progress. Start each new MVP on a dedicated branch from current origin/main after the preceding MVP is accepted and merged; reuse that branch on resume and across substages. Explicit MVP acceptance authorizes the parent to commit and push the accepted scope to its MVP branch without another confirmation; merge into main and deployment remain separate approvals. Follow delegation.md. Do not assume unavailable roles have run.

Build real behavior in production modules, not tests. Use the existing stack and native tools; rebuild stale application images/start missing services in the authorized development environment without losing data. Avoid speculative scaffolding, redundant verification and test harnesses. Use actual runtime smoke evidence where the approved criterion permits.

Continue independent approved implementation despite unrelated acceptance blockers. Block only work with a real missing prerequisite or approval; never fabricate acceptance. Use one concise progress record per MVP/standalone change and native Codex history. On resume preserve work and reconcile old plans to the current rules.

Protect user changes, credentials, data and exposed services. Never destructively clean, reset, overwrite unknown edits or remove persistent volumes without authorization. Report working behavior, concrete blockers and next action.
