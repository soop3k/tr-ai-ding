---
name: openspec-omx
description: "Connect native OMX interview, reviewed planning and Team execution with durable OpenSpec change specifications. Use for new features/MVPs, implementation, verification or resume."
---
# OMX + OpenSpec integration

Follow AGENTS.md and relevant approved product specifications. Keep native OMX/OpenSpec skills and artifacts unchanged. Use supported commands for the installed versions.

## Planning handoff
- Read relevant existing product/OpenSpec specs and active changes (e.g. `openspec list --json`). Reuse approved work without another interview or plan unless scope materially changes.
- For new scope, use native OMX `$deep-interview` to resolve ambiguities and `$ralplan` for reviewed technical planning, proportionate to the change.
- After native planning, materialize its reviewed outputs through native OpenSpec proposal/artifact guidance: proposal, capability spec deltas, design and tasks. Preserve requirements, non-goals, scenarios, decisions, dependencies and verification criteria. Do not independently discover or redesign the scope. Reconcile inconsistencies; validate (e.g. `openspec validate <change-id> --strict`) and obtain QG-1 approval under AGENTS.md before coding. Record approval with the change; native consensus/CLI readiness is not user approval.

## Execution and completion
- Give native OMX Team the approved OpenSpec change, relevant native plan/context and task references. Read pending tasks/context directly with `openspec instructions apply --change <change-id> --json`; do not launch a separate autonomous OpenSpec apply workflow.
- Mark tasks complete only after actual verification; all_done is not acceptance. Synchronize material changes to approved scope with OpenSpec and affected plan context under AGENTS.md. Resume from actual state.
- Follow project QG-2 and QG-3. After explicit final acceptance, use native OpenSpec sync/archive (avoid redundant sync if archive handles it); verify capability deltas and archive, then publish per AGENTS.md.

No additional runtime, planner, task manager or recovery logic. Native operational state stays local. This is instruction-level integration, not enforcement.
