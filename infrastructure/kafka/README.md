# Kafka runtime

Kafka runs in single-node KRaft mode with a named `kafka_data` volume and no
host-published port. Runtime clients use `kafka:9092` on the private network.
