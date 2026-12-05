# Kafka runtime

Kafka runs in single-node KRaft mode with a named `kafka_data` volume and no
host-published port. Runtime clients use `kafka:9092` on the private network.

The image is pinned by digest. The container uses a read-only root filesystem,
`no-new-privileges`, and drops all Linux capabilities. The official image's
generated KRaft configuration is written to the dedicated `/opt/kafka/config`
tmpfs and its JVM GC logs to `/opt/kafka/logs`; broker state is persisted only
in `/var/lib/kafka/data` on the named `kafka_data` volume, with `/tmp` as
scratch space. The image's built-in non-root
`appuser` remains the runtime user.

The healthcheck uses the image-provided `kafka-topics.sh --list` command to
verify broker protocol readiness, bounded by the image-provided `timeout`
command so a stalled CLI cannot leave the container healthcheck hanging.
