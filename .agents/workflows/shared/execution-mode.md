# Lean execution policy

Default FAST; choose least expensive mode adequate for actual risk. Record mode, rationale, mandatory checks and approvals once in progress. Upgrade on material risk, never downgrade to evade findings. Approved requirements override defaults.

| Control | FAST | STANDARD | STRICT |
|---|---|---|---|
| Planning | Parent, existing scope/code | Parent + needed specialist | Independent analysis/architecture as appropriate |
| Active implementation agents | Normally 1–2 | Normally 2–3 | Up to 6 if useful |
| G1/G2 approval | Combined exact artifacts | Combined unless material uncertainty/separate required | Separate |
| Review | Independent code; security by risk | Independent code; security by risk | Independent code and security |
| Correction budget | 2 | 3 | 5 |

STANDARD: new external integrations, async messaging, transactional persistence, significant schema/contract changes, complex concurrency/operations. STRICT: auth, secrets/trust boundaries, exposed security-sensitive infrastructure, irreversible migrations, material financial/risk calculation or data loss, explicit requirement. Routine UI/CRUD/config/Docker may be FAST after assessment. See review-policy.md for proportional security dispatch; required automated checks, reviews, independent tests and thresholds remain. One qualified independent test_generator can own integration/BDD/E2E; separate e2e specialist only as needed/mandated.

## Efficient execution
Deliver executable slices using existing code and native tools; avoid optional infrastructure and speculative abstractions. Parent consolidates planning, mechanical fixes, Git and evidence; invoke optional analysts/advisors only for material gaps. Bundle coherent assignments; no micro-task agents. Prefer 2–3 active specialists total, six ceiling. Reuse suitable agents and close finished ones after collecting results.
Give each assignment a concrete outcome, scope/non-goals, files, checks and stop condition. Ask for concise results. No elapsed-time budgets or tool-call quotas for productive agents. Use native wait, not rapid polling; a wait timeout is not agent failure. Preserve tool/runtime and application timeouts. If commands repeat without new evidence, inspect process/output/errors, narrow or redirect work; never retry unchanged failures blindly or repeatedly rebuild/restart. Continue independent approved work. At exhausted correction budget escalate affected lane; upgrade only with concrete justification, absolute ceiling five, no reset on agent/model/session/mode change. See feedback-loop.md.

## Approvals
Combined G1/G2: complete OpenSpec artifacts and detailed executable plan, explicit approval naming both IDs/hashes; record both only when explicitly granted. STRICT/separate: G1 before detailed G2. Material changes invalidate affected approvals. Keep exact merge and stage/AFR approvals; batch where safe. No automatic push/deploy; see continue-plan.md.

## Minimum sufficient evidence
Mandatory in every mode; not another gate or artifact.
- Identify approved criterion/concrete risk, existing evidence, smallest missing check, observable outcome and stop condition in Task Context. No open-ended proof tasks.
- Record actual command, cwd, exit status, relevant output/reference, tested revision/diff and relevant inputs/environment in existing records. One concise progress/plan/approval record per change; keep required OpenSpec and independent reviews. No extra screenshots, transcripts, matrices, proof-of-proof, raw log commits or custom validators absent concrete need.
- Reuse evidence if relevant source/dependencies/config/environment/scope unchanged and documented; report-only commit or another agent request is not a reason to rerun. Rerun failed/impacted mandatory checks after corrections and required integrated/final regression; keep targeted independent review.
- Parent actively redirects duplicate or unproductive verification and preserves valid evidence. Observability uses bounded real-path checks per run-tests.md, not vendor certification.
- When mandatory checks and independent reviews are sufficient, record verdict and immediately continue approved workflow. Optional debt is not another correction round. Missing mandatory evidence blocks; no waived gates or invented PASS.
