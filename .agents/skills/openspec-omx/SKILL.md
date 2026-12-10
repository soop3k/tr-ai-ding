---
name: openspec-omx
description: "Connect native OMX deep-interview, ralplan and Team execution with durable OpenSpec change specifications. Use for new features/MVPs, implementation, verification or resume; do not duplicate native workflows."
---
# OMX + OpenSpec integration

This is a handoff policy, not a workflow engine. Follow root AGENTS.md and applicable product specifications. Keep native OMX skills, artifacts and runtime unchanged. Use the installed versions' supported commands and skill names.

## Before planning
Read relevant baseline product specifications, existing OpenSpec capability specs and active changes (e.g. `openspec list --json`), Git state and existing evidence. Identify the change and reuse approved decisions. For an existing approved change, skip new interview/planning unless a material change is needed.

## New or materially changed scope
1. Let native OMX `$deep-interview` clarify unresolved requirements using existing specs as context, and native `$ralplan` produce/review the technical plan. Scale analysis to the change; use native handoffs and allow their artifacts to be written in their native locations. Do not run a separate OpenSpec discovery or independent planning pass.
2. After native planning completes, use the installed OpenSpec propose/artifact workflow to materialize the reviewed content as one change: proposal (why/scope/non-goals), capability spec deltas (requirements/scenarios), design (decisions/contracts), tasks (implementation and verification). Native OMX artifacts are inputs, not a second authoritative business specification. Do not independently extend or redesign the reviewed plan. Preserve requirements, test scenarios and dependencies; reconcile inconsistencies before approval.
3. Validate with the installed OpenSpec CLI (for the spec-driven schema, e.g. `openspec validate <change-id> --strict`). Obtain explicit QG-1 approval for the resulting scope/plan, not merely for the native interview. Stop before application implementation until approved. Record the approval with the change, without duplicating the plan. Preserve any native approval boundaries; don't treat internal planning consensus as user authorization.

## Execution and resume
- Use native OMX Team for implementation, not a separate OpenSpec apply agent. Give workers the active approved change, relevant native plan/context, and task references. Native OMX owns dispatch, dependencies, worker lifecycle and isolation; the project does not prescribe a second scheduler or queue.
- Read native apply instructions for the actual pending tasks and context when needed: `openspec instructions apply --change <change-id> --json`. This is a read operation, not invocation of an autonomous apply skill. The existing read-only `.agents/scripts/openspec-omx.py` is an optional compatibility helper for task IDs/relative paths, never a required gate or orchestration mechanism.
- Refer to actual task IDs or explicit unambiguous tasks.md references. The leader records completion only after actual verification. CLI readiness is not user approval; all_done is not proof of acceptance. Preserve earlier approved work on resume. Follow project Docker/Git constraints.
- If implementation reveals a material scope/design conflict, reconcile OpenSpec and affected native plan context and obtain renewed approval for affected work. Don't silently change requirements. Continue independent approved work.
- Apply independent review and risk-proportionate testing under QG-2. Use real evidence, not agent declarations. Present working functionality and limitations for QG-3.

## Completion
After explicit final acceptance, use installed native OpenSpec sync/archive workflow (do not duplicate sync if archive already handles it). Check that capability deltas are reflected in the durable specs and archive is complete. Commit the resulting spec changes with the accepted feature, then follow root AGENTS.md for push and PR creation. Never auto-merge. Do not archive unfinished or unaccepted work.

## Boundaries
No changes to native OMX/OpenSpec skills; no parallel interview, planner, autonomous apply workflow, scheduler, task ledger, or recovery mechanism. No application edits by the leader. Native operational state remains local. This skill is guidance, not technical enforcement; verify actual runtime behavior.
