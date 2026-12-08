# MVP-0B B5 observability and proxy foundation

The default Compose stack remains local-only: `ingress` binds only to
`127.0.0.1:${INGRESS_PORT:-8080}` and database, Kafka, OTLP, Prometheus and
Loki ports are not published. Jaeger, Grafana and Kafbat are reachable only
from the internal network unless the explicit `public` profile is enabled.

The foundation provisions Prometheus (7-day TSDB retention), Loki (7-day
retention with a filesystem compactor), Grafana datasources, Promtail Docker
log collection, Kafbat, and Jaeger Badger storage with a 7-day TTL. Named
volumes are persistent; do not use `docker compose down -v`.

## Authorized HTTPS exposure

The `ingress-public` service is opt-in and is excluded from the default
profile. Before an authorized deployment, prepare DNS, a certificate/key and
an htpasswd file outside Git, then set `APP_DOMAIN`, `GRAFANA_DOMAIN`,
`JAEGER_DOMAIN`, `KAFKA_UI_DOMAIN`, `TLS_CERT_PATH`, `TLS_KEY_PATH`, and
`BASIC_AUTH_FILE`. It redirects HTTP to HTTPS and applies Basic Auth to all
four virtual hosts. Keep `PUBLIC_BIND_ADDRESS=127.0.0.1` until the deployment
approval explicitly permits a public bind.

Validate without starting the public profile:

```sh
docker compose config --quiet
docker compose --profile public config --quiet
```

The public profile will fail at startup if certificate or htpasswd files are
missing. This is intentional; TLS and authentication material must not be
silently bypassed.

