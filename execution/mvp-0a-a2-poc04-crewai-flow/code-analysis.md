# POC04 code analysis

The production backend currently contains Django health/bootstrap only; it has
no worker, Flow adapter, job persistence, or application domain modules. The
safe bounded implementation is therefore an isolated `tests/poc04/**` harness
with pinned CrewAI dependencies, a Docker runner, real Kafka/PostgreSQL
integration, and contract/integration tests. Reuse POC02 manual-ACK and
transaction patterns plus POC03 trace/redaction runner controls. Do not modify
production, Compose, or backend dependency locks in this PoC.
