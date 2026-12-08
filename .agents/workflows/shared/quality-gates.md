# Quality gates

- QG-1 Task: approved outcome and executable behavior, verified scope/diff/ownership, actual unit/component and applicable lint/type checks, criteria met, result report saved.
- QG-2 Feature: integrated actual behavior, all tasks QG-1, integration/BDD/applicable E2E, contracts, coverage/criteria as applicable, independent code and required security review/checks, strict OpenSpec validation. Verify archive changes too; request merge approval only afterward.
- QG-3 MVP: all required features merged/verified, complete regression, coverage/security and product acceptance/deployment readiness. Remote checks only with authorized access, otherwise NOT_RUN.

## Verdict
Parent owns verdict; no automatic CI enforcement. Read review-policy.md and execution-mode.md.
- PASS: all mandatory evidence at integrated revision passes, no unresolved blocker; NOT_APPLICABLE only for genuinely excluded scope.
- FAIL: mandatory executed check fails or material blocking finding.
- BLOCKED: mandatory evidence, reviewer/test execution or environment/permission missing. No conditional PASS, waiver or fabricated results.
Independent code_reviewer and required security_auditor must return actual current-revision evidence covering integrated diff (valid initial review + justified targeted re-review/closure). Parent self-review is supplemental. Required real Docker build/test cannot be replaced by config/dry run/static checks.
Record verdict, revision/diff, commands/results, reviewer identities and report references in progress.md. Recheck relevant changes incl. archive; correct invalid prior PASS on resume, preserve history. FAIL/BLOCKED: keep affected acceptance active; do not archive/merge/mark it complete. Block implementation only where the missing capability, material risk or explicit approval is a real prerequisite; follow continue-plan.md. Recover via feedback-loop.md and continue independent approved implementation. No promotion of a missing mandatory check to PASS. Apply continue-plan.md before stopping.
Nonblocking debt/info and valid future-gate findings do not block PASS; record owner/deadline and enforce at named gate. Never relabel current mandatory risks to defer them.

## Delivery evidence
Use minimum sufficient evidence (execution-mode.md) and real representative tests (run-tests.md). No extra reports/checks after approved criteria demonstrated unless mandatory, changed inputs or concrete risk. PoC proves technology suitability by the smallest actual runnable use case, including a real authorized application smoke test or existing applicable test evidence. No standalone harness or duplicate test when the capability is already demonstrated. Product reliability and final required checks remain separate. Functional scope requires reusable production code and observable behavior; test-only implementations or runtime imports of tests fail acceptance. Approved disposable PoC satisfies only its experimental criterion. No invented gates, speculative tooling, optional cleanup blockers or weakened tests. See .agents/PROJECT_CONTEXT.md for Docker image version policy.
