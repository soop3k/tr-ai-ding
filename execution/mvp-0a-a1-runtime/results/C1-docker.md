# C1 Docker correction result

Status: PASS
Base: `5c5bbab`; final verification: `a5668b4`.

- Removed Kafka from backend startup dependencies.
- Pinned external PostgreSQL, Kafka, and Nginx images by digest.
- Hardened PostgreSQL/Kafka roots and documented tmpfs exceptions.
- Added `backend/.dockerignore` and local-only ingress binding.
- Added `KAFKA_LOG_DIRS=/var/lib/kafka/data`; verified topic persistence across
  a fresh restart and protocol-level Kafka health.

Delegated verification: Compose config passed; fresh Kafka topic persistence
passed; backend dependency remained PostgreSQL-only. Parent runtime BDD later
passed `6/6`.
