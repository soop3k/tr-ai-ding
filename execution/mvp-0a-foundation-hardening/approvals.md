# Approval record — mvp-0a-foundation-hardening

G1 specification: APPROVED — user text: `approve`, 2026-12-04

Artifact paths + SHA256 / exact scope / user approval text and time:

- `openspec/changes/mvp-0a-foundation-hardening/proposal.md`
- `openspec/changes/mvp-0a-foundation-hardening/specs/runtime-foundation/spec.md`
- `openspec/changes/mvp-0a-foundation-hardening/design.md`
- `openspec/changes/mvp-0a-foundation-hardening/tasks.md`
- Exact scope: A0 foundation hardening only; no A1+ runtime or business behavior.
- SHA256:
  - proposal.md: `3bbff125fd5ab834440bc0d85b05fb503e5a209be8ea9ee966342f2ad668247c`
  - specs/runtime-foundation/spec.md: `8451c028c5e05191d7a00dc98fc12ffb6cffc355a1c25a480063429ea87ff94b`
  - design.md: `2a19bf9dc1539d3dbf8b29c713acb025d0954229140265f919e2cdea618132ae`
  - tasks.md: `06bf50872becee2d2b50220ecf07a21dd7d186b21dea420d12e2a90383133461`

G2 detailed plan: APPROVED — user text: `approve`, 2026-12-04
Plan SHA256 / user approval text and time: `7fe5664c09758d22d1d7dceb62ec40ec38a17f83d17f91b648fe6f84495748fa`; user approved 2026-12-04.

Merge: NOT_STARTED
Feature commit SHA / base SHA / gate evidence / user approval text and time: Pending implementation and QG-2.

## Reconciliation approval — 2026-12-05

User approval: `approve`, followed by `easiest`.

The least-disruptive reconciliation selected by the parent and approved by the user is:

- retain the current digest-pinned Chainguard implementation rather than reverting to Alpine;
- accept complementary host Compose-policy validation and container snapshot validation boundaries, with both invoking the canonical validator;
- add explicit audit/lock verification for the `setuptools` build backend;
- exclude unrelated dirty `.codex/config.toml` from the candidate revision;
- preserve `codex-debug/` and add ignore protection so it remains outside Git and Docker context;
- create one exact candidate revision and repeat independent code, security, architecture, integration, and container review before QG-2.

This approval revises the affected implementation-plan/design/task-context decisions while preserving the original G1/G2 approval records and archived change.
