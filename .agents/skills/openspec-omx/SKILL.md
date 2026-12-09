---
name: openspec-omx
description: "Bridge the approved project MVP specification and OpenSpec change to real OMX/Codex implementation agents. Use when asked to implement, resume, apply or verify a feature/MVP on the OMX experiment, including when a native OpenSpec apply workflow is selected. Use existing requirements and tasks rather than interviewing or planning again."
---
# OpenSpec to OMX

OpenSpec owns scope, requirements and task completion; OMX owns execution and coordination. Use the project's root AGENTS.md as policy. No new scheduler, plan, gate, approval format or persistent handoff state.

## Prepare or resume
1. Read the relevant product specification and existing progress/approval, actual Git status and active OpenSpec changes. Use `openspec list --json`. Reuse an active change and accepted artifacts. Start the new MVP branch only under the project Git policy; preserve existing edits, archives and running work.
2. If the requested increment has no change, use the installed native OpenSpec propose/continue workflow. Cite the applicable product decisions and requirements in the change. Keep stable task identifiers and useful dependency notes in tasks.md, not a second plan. Validate with the native CLI. Present the exact scope and plan for one user approval; do not code before it. Reuse an existing approval for unchanged work. Do not repeat deep-interview, ralplan, autopilot planning or workshops for already approved decisions.
3. For an approved active change run:
   ```bash
   python3 .agents/scripts/openspec-omx.py <change-id>
   ```
   This calls `openspec instructions apply --change <id> --json`. Read all returned contextFiles in the current checkout, project context, applicable operation guidance and the native instruction. Apply required lifecycle actions if configured; never bypass blocked state. Resolve real dependencies from approved task text and code. If all_done, do not launch implementation; verify acceptance/archive readiness instead. CLI readiness is not user approval.

## Dispatch and integrate
- Choose the next ready bundle of incomplete task IDs. Independent implementation work can run concurrently; dependencies, shared writes and required independent tests/review constrain the split. Read native agent descriptions and select appropriate roles, not a fixed mapping. Every agent chooses its own relevant skills and may request help through the leader.
- For each bundle obtain an on-demand handoff using `python3 .agents/scripts/openspec-omx.py <change-id> --task <native-id> --task <native-id>`. IDs are the CLI-returned ids, not necessarily the numbers in the Markdown descriptions. Pass that JSON and the approved scope/approval reference to an actual native OMX/Codex agent along with the applicable specification paths, expected outcome, dependency prerequisites, exclusive write scope and verification. Worker paths are relative to its checkout; ensure the approved artifacts are available there, including uncommitted approved files where applicable. Do not assume all worker worktrees contain them.
- Use native named agents by default; optionally use OMX Team for genuinely parallel bundles in a dedicated tmux window. If using the documented `omx team N:executor "<task>"` or installed Team skill, supply the existing OpenSpec task IDs, explicit bundle boundaries and context, not a request to create a new plan. Pick N based on actual independent work and configured limits. Keep one execution owner per bundle; do not also launch the same native agents. Inspect actual status, worker identity and results using native tools. If a launch fails, report the actual error, preserve existing work and continue independent approved work via available agents.
- Workers implement only assigned tasks; never change product requirements, task checkboxes, approval records or archive changes. They report the actual changes, executed checks, blockers and next action tied to task IDs. The leader integrates worker edits, checks real behavior and required independent verification, then alone ticks the corresponding original tasks.md checkboxes when their acceptance conditions are met. Do not tick partial, deferred or merely reported work. Native OMX completion is not OpenSpec acceptance.
- Reread native apply instructions after integration/resume; tasks.md is the sole durable task ledger. Dispatch only remaining ready work; do not restart completed bundles or generate a new plan. Preserve task IDs/descriptions and existing evidence. Material scope changes require updated OpenSpec and approval; actual failures require targeted corrections, not another planning phase.
- When native state is all_done and actual approved acceptance is satisfied, use installed native OpenSpec archive workflow. Do not archive on worker status alone. Respect separate substage and final MVP acceptance. Final MVP acceptance authorizes commit/push per root AGENTS.md; merge/deploy separately approved.

## Boundaries
The helper is read-only and does not launch OMX, infer readiness from dependencies, validate approvals or enforce acceptance. The leader retains those decisions. Its stdout is transient handoff data, not a file to commit or a new plan. No automatic retry loops, extra evidence reports or technology skill assignment tables.
