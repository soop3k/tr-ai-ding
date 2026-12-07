# Risk-based review

Approved scope and criteria govern; reviewer findings are evidence, parent owns gate verdict. No invented acceptance criteria or hidden waivers.

## Findings
Severity CRITICAL/HIGH/MEDIUM/LOW/INFO reflects impact, exposure, likelihood and confidence; disposition is separate:
- BLOCKER: confirmed material defect/risk or violated current mandatory criterion; cite evidence and impact. Investigate/escalate credible material uncertainty.
- REQUIRED_BEFORE_RELEASE: named future approved gate, only when current risk permits and not mandatory now; record owner/rationale/gate.
- TECHNICAL_DEBT: justified nonblocking improvement with owner/backlog.
- INFORMATIONAL: optional observation.
Mandatory failed check = FAIL; missing mandatory evidence = BLOCKED regardless of labels. Nonblocking findings permit PASS if all mandatory evidence passes. Review verdict PASS/CHANGES_REQUIRED/BLOCKED is evidence, not gate verdict. Preserve findings/classification; escalate unresolved material disagreement. A clean scan does not erase real risk.

## Ownership
Security: actual vulnerabilities, credentials, access, exposure, supply-chain risk. Code: behavior, contracts, regressions, meaningful test gaps. Docker: builds/locks/container seams. Architect: architecture/contracts. Parent: scope/Git/evidence freshness/dedup/routing. Mechanical checks use actual native output; no optional specialist for housekeeping. Missing locks or mutable dependencies may violate approved requirements or create real risk, not automatically exploitable vulnerabilities. Outdated packages, absence of private mirrors or digest pinning are not automatically blockers. Read .agents/PROJECT_CONTEXT.md Docker policy; reconcile conflicting derived artifacts. Preserve user changes; never commit raw sensitive logs. Stale evidence requires refresh, not a vulnerability label.

## Proportional security
Private single-user trading MVP, manual real execution, not banking or enterprise compliance. Internet exposure, secrets, data integrity and external API/LLM costs still matter; reassess when scope changes.
- Dedicated auditor when mandatory by mode/spec or material changes to auth, exposure, secrets/trust boundaries, external provider/LLM integration, sensitive data or supply chain. Routine UI/indicators/internal changes or unchanged monitoring boundaries do not independently trigger an auditor. Code review and applicable scanners remain; never downgrade to evade review.
- Review changed and affected boundaries: applicable secret redaction, proxy/HTTPS/access, SQL injection/XSS/CSRF, exposed ports, dependencies, untrusted inputs and spend controls. OWASP is guidance, not a new certification requirement.
- No vendor-internal audits, unauthorized intrusive scans, enterprise hardening, zero-CVE demands irrespective of policy/risk, new security infrastructure, custom validators or formal threat-model artifacts absent explicit requirement or concrete material risk. Optional hardening is justified nonblocking debt, not automatic blocker.
- Parent provides bounded scope, existing evidence, required checks and exit condition in Task Context. Blocker needs violated criterion or credible material exposure, evidence and minimal remediation. Mandatory scanner failures/unavailability and unresolved material risks still block; never waive because app is small.
- Reuse valid native scanner/review evidence; finish concise existing report when sufficient. No supplementary audit, duplicate proof or new gate.

## Independent review and correction
Initial independent review covers integrated feature diff and affected boundaries. Stable finding IDs; parent consolidates duplicates, records baseline revision/diff, scope and evidence. Batch compatible fixes, rerun failed/impacted mandatory checks; independent targeted re-review uses previous report, correction diff and refreshed evidence. Reviewer returns current-revision evidence and explicit closure, justifies retained unaffected evidence. Report new material findings even outside corrected lines. Full repeat only for materially changed scope/security/contracts/architecture, invalid baseline or unjustifiable targeted coverage. Final coverage = valid initial + incremental review, never parent self-review substitute. Follow execution-mode.md budgets and approval rules.
Review real behavior: missing production functionality, mock substitutes, speculative tooling/tests and unjustified abstractions block only when material or mandatory scope violation; otherwise optional debt. No unrelated cleanup rounds.
