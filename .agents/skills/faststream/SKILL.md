---
name: faststream
description: "Implement FastStream Kafka handlers, transactional Inbox/Outbox and durable retry."
---
# faststream

Inspect installed API, actual acknowledgment behavior and existing consumer groups, envelope, partition key and trace headers. Commit durable effects and dedup before ack. Reuse approved Outbox publisher; preserve ordering, retry, fencing and recovery. Classify poison messages separately from transient infrastructure failures; use DLQ only where approved. Bound concurrency; avoid blocking the event loop. Use existing required real Kafka/PostgreSQL verification, not broker certification.

Follow AGENTS.md, the approved product scope and existing repository conventions. This skill adds no gates, mandatory scenarios, dependencies or architecture changes.
