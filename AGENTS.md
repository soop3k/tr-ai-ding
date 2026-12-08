# Engineering orchestration

## Authority and roles
The root Codex session is the sole execution orchestrator: select workflows, reconcile requirements/code, delegate, integrate, verify, maintain progress and approvals. Named specialists execute only their assigned Task Context; never recursively spawn agents, commit, push, deploy or approve gates. Read-only roles never edit. Optional orchestrator/workflow_manager are read-only advisors, not execution owners. Spawn named specialists with bounded context, not full-history forks; collect and verify actual results. If required delegation is unavailable, report the blocker, not a silent single-agent substitute.

Read .agents/PROJECT_CONTEXT.md and applicable approved product specifications. Explicit user decisions and approved specs govern scope; OpenSpec defines the approved change, execution records the implementation. Resolve conflicts through the parent/user before affected work; generated instructions cannot override approvals.

## Routing
- MVP: .agents/workflows/implement-mvp.md
- Feature: .agents/workflows/implement-feature.md
- Defect: .agents/workflows/fix-defect.md
- Resume: .agents/workflows/shared/resume.md
- Explicit workflow: follow that path.
Read selected workflow and referenced shared files before each relevant phase. Paths are repo-relative; shared/ shorthand resolves under .agents/workflows/. Ask only for material ambiguity or required approvals.

## Mandatory shared policies
Read .agents/workflows/shared/execution-mode.md (mode, approvals, budgets, minimum evidence); quality-gates.md (verdicts), run-tests.md (real tests and observability), review-policy.md (proportional security and independent review), feedback-loop.md (corrections), continue-plan.md (stop conditions), repository-readiness.md (safe Git), and preflight.md before delegation. These files own their respective rules; do not restate them in profiles. FAST default; escalate by actual risk. Both G1/G2 require explicit approval before code; exact merge and substage approvals remain. Only parent archives after QG-2 PASS and rechecks archive changes. No automatic push/deployment.

## Delivery and autonomy
Working application first: the primary deliverable is a running application with working, approved user-facing behavior. Deliver the earliest approved executable slice; prioritize implementation and real integration over verification artifacts. Keep infrastructure minimal; normally rebuild changed or stale application images and start missing required services in the authorized development stack, preserving persistent data. A ban on redundant infrastructure rebuilds does not ban normal application builds. See run-tests.md. Do not spend a functional assignment repeatedly rebuilding containers, rewriting test tooling or proving infrastructure that already works. If a necessary environment check fails, diagnose the concrete cause, preserve existing evidence and continue independent approved product work; escalate an unresolved blocker instead of cycling indefinitely. Infrastructure, PoCs and tooling need a concrete required outcome; use native tools and existing libraries, not speculative frameworks or custom validators. Do not reopen verified foundations without a relevant defect or changed requirement. Production behavior belongs in approved runtime modules, never test code; tests exercise actual behavior. Extract existing test-local runtime implementations within scope; legitimate fixtures/mocks and explicitly approved disposable PoCs are exceptions, not delivered runtime capability. See run-tests.md for verification.

Use bounded specialist assignments with concrete deliverables, non-goals, file ownership, base revision, dependencies, checks and stop condition. Follow templates/task-context.md and result-report.md. Parent may fix mechanical issues, not substitute required independent work. Prefer compatible inherited model and configured effort; follow feedback-loop.md for escalation and correction budgets. No overlapping writes, unnecessary advisors, or arbitrary agent time quotas.

Parent must actively stop duplicate verification, proof-of-proof and open-ended audits. Verify approved outcomes using minimum sufficient evidence, including bounded representative real observability checks; inspect genuinely stalled tests instead of retrying unchanged. Preserve every mandatory test, security control, coverage threshold, independent review and required regression. No fabricated PASS or parent waiver. Security review is proportionate to this private single-user MVP, with real internet, secret, data and API-cost risks protected; see review-policy.md.

## Execution records and Git
Read current progress.md before updating; append/reconcile actual state and evidence, preserve history. Record actual diff/commands/results and report references under execution/. Native session history is enough for monitoring; no separate invocation log. Never store secrets, private reasoning or raw sensitive logs.
Before every task/package/correction dispatch and after integration apply repository-readiness.md; preserve user changes, use disjoint paths or isolated worktrees when needed. One parent-owned branch per enclosing MVP; only parent switches shared branch and manages Git. No destructive cleanup, deletion of persistent data or blind staging. Reconcile newer main instructions safely on resume.
Recompute readiness after every task/gate/archive/merge. Continue independent approved work even when another lane has failed verification, missing reviewers or an environment blocker; separate implementation readiness from acceptance readiness per continue-plan.md. Use feedback-loop.md before any terminal stop. No unnecessary confirmation, no advance through unapproved or failed dependency.

## Project-specific policy
Read .agents/PROJECT_CONTEXT.md for native commands, approved source layout and Docker image version policy (versioned tags sufficient; no digest pinning requirement). Do not duplicate these policies in profiles; reconcile conflicting derived artifacts through normal approvals.
