# OMX + OpenSpec experiment

This branch uses Oh My Codex instead of the removed hand-built multi-agent workflow. Use [the experiment runbook](OMX_EXPERIMENT.md). Existing application, specifications, OpenSpec history and technical specialist TOMLs are retained. The old orchestration roles, workflow templates, validators and setup tasks are removed. A few inert redirects preserve links in historical specifications. The root AGENTS.md is the project policy; OMX supplies coordination mechanics. Do not run both orchestration processes for the same task. Use $openspec-omx for implement/resume/apply; its read-only handoff script transfers native OpenSpec task/context data to OMX without a second plan.

Install selected upstream technology skills at project scope using the setup script; they remain reusable across roles. No static skill-to-agent mapping. Use the existing UI/UX skills, and local CrewAI/FastStream guidance until better verified upstream replacements are selected. Do not install unrelated plugins or skills.

The experiment is not a migration of a live VPS. Run it in an isolated worktree/session and evaluate actual agent execution before adopting it on main.
