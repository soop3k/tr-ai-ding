---
name: openspec-omx
description: "Connect native OMX planning and execution to OpenSpec without duplicating workflows."
---
# OMX + OpenSpec integration

Follow AGENTS.md and approved product specifications. Use installed native skills; do not replace OMX or OpenSpec internals.

- Identify the relevant OpenSpec change. Resume approved tasks without new interview/planning or repeated state discovery.
- For new or materially changed scope, use native OMX interview and planning only as needed. Materialize reviewed requirements, design, scenarios and tasks in OpenSpec using its native artifact workflow; validate and obtain user approval before coding. Do not run a second discovery/planning workflow.
- Implement using native Codex/OMX execution; Team is optional. Give workers only relevant approved task context when used. Read OpenSpec apply instructions when needed (`openspec instructions apply --change <change-id> --json`); do not launch competing execution loops.
- Mark tasks done after actual verification. Reuse valid evidence and native review; run missing or affected checks only, plus required acceptance regression. No separate verification stages, polling loops or repeated validation for unchanged artifacts.
- After final user acceptance, use native OpenSpec sync/archive (avoid redundant sync), then publish per AGENTS.md.

Keep native operational state local. No custom orchestration or additional quality gates.
