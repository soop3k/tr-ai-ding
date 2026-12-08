---
name: crewai
description: "Implement native CrewAI Flows, Crews, deterministic Python steps and AI tasks."
---
# crewai

Inspect installed CrewAI API and existing Job Registry integration. Use native Python Flows for approved jobs, Crews only for AI tasks. Python-only execution must not require model credentials. Keep AI definitions in approved YAML and domain logic in Python. Use existing durable step history, generation, lease/fencing, cancellation and retry/checkpoints; preserve completed steps where required. AI calls use approved routing, budget and validation; redact secrets. Demonstrate actual runtime behavior with existing checks, no alternative workflow engine.

Follow AGENTS.md, the approved product scope and existing repository conventions. This skill adds no gates, mandatory scenarios, dependencies or architecture changes.
