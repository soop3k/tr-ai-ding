# POC02 FastStream and Inbox harness

From the repository root, run `python3 tests/poc02/run.py` with Docker and
Docker Compose v2 available. The runner builds an amd64 CPython 3.12 check
image using hash-verified wheels from PyPI, starts only the repository's Kafka
and PostgreSQL services in a randomly named Compose project, and waits for
both health checks. The non-root check container joins the internal runtime
network. There are no published host ports or Docker socket mounts.

The runner creates disposable credentials and passes them by environment.
Diagnostic output is bounded and the generated database password is redacted.
A missing prerequisite exits with status 2. Run the tests through this runner
so test topics, groups, and schemas stay within its isolated services. The
runner removes its generated check container, image tag, project network and
data volumes. Removing those volumes also removes the Kafka topics and group
offsets. The PostgreSQL probe rolls back its schema and verifies its removal.

The checks establish that all three partitions can deliver concurrently while
their handlers are suspended, verify decoded data and transport metadata, and
read committed offsets independently through Kafka's Admin API. The offset
probe uses `AckPolicy.MANUAL` and `max_workers=3` on a single topic. FastStream
0.7.9 uses distinct group members for concurrent manual acknowledgement.
`KafkaMessage.ack()` commits the member's current positions. The probe checks
that ACK in one handler leaves offsets unchanged for other suspended handlers
and that a handler can return without committing its offset.

Kafka's transport offset and FastStream's derived message ID do not establish
the canonical event identity. Later POC02 work owns Inbox transactions,
commit-before-ACK ordering, and recovery across restart and rebalance.

The [POC02 requirements](requirements.txt) record exact PyPI wheel names and
SHA-256 hashes for FastStream, Aiokafka, and their resolved dependencies.
The image resolves Django, psycopg, pytest, and Ruff from the existing backend
hash-pinned files. [FastStream's Kafka ACK reference](https://faststream.ag2.ai/latest/kafka/ack/)
describes the public acknowledgement policy and message annotation.
