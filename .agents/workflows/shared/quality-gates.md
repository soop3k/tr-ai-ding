# Quality gates
QG-1 Task: scope/diff verified, criteria met, actual unit/component tests and applicable lint/type checks pass, no ownership violations, result report saved. Parent verifies before accepting task changes.
QG-2 Feature: integrated diff verified, all tasks QG-1, integration/BDD/applicable E2E, security and independent review, required contracts and criteria pass; coverage thresholds as applicable; OpenSpec strict validation. No mandatory NOT_RUN. Verify archive changes too. Request merge approval only afterward.
QG-3 MVP: all required features merged/verified, complete regression, coverage and security gates in the applicable approved specification, all product acceptance criteria including deployment readiness; actual remote checks only with authorized access, otherwise report not run and do not claim complete. Review evidence at exact revision. Record command/output/exit status. Parent owns gate verdict; these instructions are not automatic CI enforcement.

## Mandatory verdict rules
- PASS: all mandatory checks passed with actual evidence for the integrated revision; justified NOT_APPLICABLE only when the approved scope genuinely excludes a check.
- FAIL: a mandatory executed check fails or material findings remain.
- BLOCKED: mandatory evidence is missing, a required reviewer/test agent cannot execute, or environment/permission prevents a mandatory check. Record the failing or missing check and recovery action. No PASS WITH LIMITATIONS, conditional PASS, or waiver by the parent.
- Independent code_reviewer and security_auditor must actually return review evidence for the integrated diff. Parent self-review is supplemental only. A successful spawn alone is not evidence.
- A required Docker build/test must run successfully; compose config, dry runs and static validation are not substitutes.
- Record verdict, verified revision/diff, test commands, independent reviewer identities and report references in progress.md. If FAIL/BLOCKED, keep change active, do not archive, request merge approval, mark COMPLETED, or advance dependent work. Continue only independent approved work.
- Recheck gate evidence after any relevant change, including archive diff. Invalid prior PASS must be corrected on resume; do not silently rewrite history.
