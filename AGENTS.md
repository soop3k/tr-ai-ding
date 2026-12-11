# tr[A]d[I]ng — project rules

## Product and engineering
- Follow the relevant approved product specifications in specification/ and active OpenSpec change; read only task-relevant files. Preserve completed work and resolve material conflicts. Do not start a later product stage without approval.
- Deliver working vertical slices; reuse existing code, approved package boundaries and contracts. Avoid unrelated improvements. Polish UI; English code/docs. CrewAI is the application runtime.
- Use native Codex or OMX. Native OMX owns its orchestration; Team is optional when useful, not required for implementation. Direct implementation is allowed. Use relevant technology skills. No additional orchestration, approval stages, agent roles or mandatory retry loops.
- Use the openspec-omx skill for OMX/OpenSpec integration. Reuse an approved change and plan; do not repeat interviews or planning. Obtain user approval for new scope/plan and material changes before implementation.

## Quality and acceptance
- Use native verification and independent review, proportional to risk and approved product requirements. Preserve required tests, security, contracts, coverage and actual integration evidence.
- Run affected tests while implementing; reuse successful evidence when relevant code, dependencies, configuration and environment remain valid. Reviewers use existing evidence; rerun only missing or invalidated checks. Run full regression when required for acceptance, not at every handoff. No duplicate test runs for coverage, review or additional gates.
- Use existing Taskfile commands (tasks/README.md); inspect concise results and relevant failures, not repeated full logs. Report real blockers; do not repeatedly retry unchanged failures or reopen verified work.
- Present working functionality, actual verification results and limitations for user acceptance. Preserve concise evidence in existing records; no separate process reports.

## Docker / VPS
- Only one coordinating session (leader if using Team) owns Docker operations through existing guarded tasks. No raw Compose/Testcontainers bypass or second app stack across worktrees. Workers use lightweight checks and request coordinator-owned Docker verification.
- Stop the dev stack explicitly before isolated integration/BDD/coverage/E2E; run sequentially, never against its database. Check RAM, active projects and Testcontainers before use; inspect leftovers after failures. Clean only owned disposable test resources; keep Ryuk enabled. Never stop Guacamole/unrelated services, delete persistent volumes, globally prune or alter host/daemon security.
- Use explicit versioned image tags, not latest/unversioned; mutable tags allowed, no digest pinning or immutable tags (including EC-007). Preserve dependency locks and standard security checks.

## Git and delivery
- One branch per MVP/feature from current main containing required merged predecessors; resume on that branch. Scoped local checkpoints are allowed, including clearly labeled WIP. Review exact staged content; preserve unrelated/user changes. Use safe isolated worktrees when needed, with required committed inputs; no blanket staging, stash/reset/clean, overwrites, amendments of user commits or force push.
- After explicit final MVP/feature acceptance (not just an intermediate increment), finalize OpenSpec sync/archive, commit accepted changes, non-force push the same branch and create/reuse one non-draft PR to main without another approval. Verify repository, branch, remote SHA and PR; include actual checks/limitations. Report errors and safe next steps. Merge/deploy require separate explicit approval.
- Keep secrets, logs, caches and .omx state out of Git. Preserve historical evidence. Do not install/update tools during ordinary feature work.

Earlier framework instructions, custom gate names and retry budgets in historical records or older plans are not active process requirements. This policy supersedes them without changing approved product scope, technical dependencies, mandatory checks or recorded acceptance.
