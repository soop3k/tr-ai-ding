# POC04 — P04.1 CrewAI Flow scaffold

This directory is the test-only P04.1 compatibility boundary for the approved
CrewAI version. It does not contain a Flow implementation, integration tests,
production worker code, or application code. Those belong to P04.2 and later
tasks.

The runner builds the pinned Python 3.12.8 Bookworm image and checks:

- `pip check`;
- Python compilation and Ruff; and
- importability of `Flow` and `start` from `crewai.flow.flow`, with no provider
  credentials or LLM invocation.

Run it from the repository root with:

```bash
sg docker -c 'python tests/poc04/run.py'
```

`requirements.txt` contains the complete 120-wheel closure resolved for
CrewAI 1.15.50 and Ruff 0.14.10 on CPython 3.12 linux/amd64. Every exact
version and wheel SHA-256 is required by the image build; the CrewAI wheel
hash is `3a469212ed704ecb417ee55660c61b8c57337aeab7ce8ea0c6b645866343e80f`.
