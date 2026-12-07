# Execution records
Parent creates execution/<mvp>/progress.md and execution/<change-id>/{requirements-analysis.md,code-analysis.md,implementation-plan.md,approvals.md,progress.md,tasks/<id>/{context.md,result.md,test-results.md,review.md}} as needed. Use templates. Store concise evidence and revisions, not secrets or private reasoning. No separate agent invocation log; use native Codex session history. No checkpoint.md; resume from progress and reports. Do not mark anything complete before verification.

Overall progress accounts for every authoritative plan ID, links stage/change records, records readiness and explicit stop reason, and persists the next action. Reconcile historical evidence without erasing it. See .agents/workflows/shared/continue-plan.md and repository-readiness.md.
