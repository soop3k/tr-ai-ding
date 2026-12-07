# Development workflows

Read root AGENTS.md and .agents/PROJECT_CONTEXT.md before execution. These Markdown instructions are executed by the parent Codex session, not a standalone engine.

- [Implement MVP](implement-mvp.md): rolling planning and dependency-aware feature execution.
- [Implement feature](implement-feature.md): requirements, OpenSpec, plan, implementation and verification.
- [Fix defect](fix-defect.md): reproduce, scope approval or OpenSpec, explicit plan approval and regression tests.
- [Resume](shared/resume.md): reconcile actual state and progress.

For complex work, the parent may request `orchestrator` to advise on overall coordination and `workflow_manager` to design the execution DAG and failure paths. Neither may execute or delegate the workflow. The parent owns approvals and execution.

Shared steps and templates live in shared/ and templates/. Relative workflow references resolve from this directory; full repository paths resolve from root. See shared/execution-mode.md: FAST default, STANDARD/STRICT by risk, combined explicit G1/G2 where permitted, correction budgets 2/3/5, three quality gates and explicit merge approval. See [setup](../README.md).

All entrypoints use shared/preflight.md, compatible inherited models, scoped named agents (no full-history fork), and strict PASS/FAIL/BLOCKED gates. Missing mandatory independent reviews/builds block progression. Parent is not a fallback implementation or review agent.

Continuous execution: [plan loop](shared/continue-plan.md) accounts for every plan item and resumes after milestones; [repository readiness](shared/repository-readiness.md) is mandatory before every package/task dispatch. Existing approval boundaries and quality gates remain unchanged.
