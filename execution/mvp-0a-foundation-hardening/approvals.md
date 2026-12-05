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

G2 detailed plan: APPROVED — original user text: `approve`, 2026-12-04; reconciled plan approved by user text `approve` / `easiest` / `first`, 2026-12-05.
Plan SHA256 / approval trace: superseded original `7fe5664c09758d22d1d7dceb62ec40ec38a17f83d17f91b648fe6f84495748fa`; reconciled `232ca1b5e8480084a37f967b942f4801f6ca29f20a7e0cb61daf616fff4d2371`.

Merge: NOT_STARTED
Feature candidate SHA / base SHA / gate evidence / user approval text and time: implementation `66ef6df83850f0038f19ac4583aa4d228a194a4c` / base `8b31ff67dda48bab01e56380ed1e65447bca6660`; final evidence reconciliation pending confirmation review; merge approval not requested.

## Reconciliation approval — 2026-12-05

User approval: `approve`, followed by `easiest`.

The least-disruptive reconciliation selected by the parent and approved by the user is:

- retain the current A0 implementation while correcting the base to digest-pinned Python 3.12 Alpine (`sha256:c5ba3deef00c7758561a0f03c26f44f10589263d40e732b8748e0d1f38f6dd89`), with no package installation or mutable package upgrade;
- accept complementary host Compose-policy validation and container snapshot validation boundaries, with both invoking the canonical validator;
- add explicit audit/lock verification for the `setuptools` build backend;
- exclude unrelated dirty `.codex/config.toml` from the candidate revision;
- preserve `codex-debug/` and add ignore protection so it remains outside Git and Docker context;
- create one exact candidate revision and repeat independent code, security, architecture, integration, and container review before QG-2.

This approval revises the affected implementation-plan/design/task-context decisions while preserving the original G1/G2 approval records and archived change.

## Final reconciliation approval — 2026-12-05

User selected `first` after the security review found that the public Chainguard digest resolved to Python 3.15.2, outside the declared Python 3.12 contract. The final approved base is the digest-pinned Python 3.12 Alpine image recorded above. The validator and container tests must enforce this exact digest and Python 3.12 runtime.

Replacement artifact hashes for the reconciled plan:

- `openspec/changes/mvp-0a-foundation-hardening/design.md`: `f96ed565c64300a684cec6c33a9c3b8fccab98f15a38d1a2341f9ce2c1e68ccb`
- `openspec/changes/mvp-0a-foundation-hardening/tasks.md`: `492e0663e0dc3f612cf01834f71736fd4c58eb1ecd4339cc7fb0c19afae176b3`
- `execution/mvp-0a-foundation-hardening/implementation-plan.md`: `232ca1b5e8480084a37f967b942f4801f6ca29f20a7e0cb61daf616fff4d2371`
