# Konfiguracja i kontenery (P)
Jeden compose.yml. Wspólny backend image, różne entrypointy. `pip-compile` lock base/dev, npm ci, Docker multi-stage; nie instalować runtime na hoście. Jawne wersjonowane tagi obrazów Docker (np. `python:3.12-slim`, `node:22-alpine`); bez `latest` i bez tagów niewersjonowanych. Tagi mogą być zmienne. Pinowanie przez SHA256 digest, niezmienność tagu i identyczność binarna buildów nie są wymagane. Wersje pakietów i lockfiles po PoC pozostają wymagane. Standardowe buildy i kontrole bezpieczeństwa pozostają; brak digestu nie jest podstawą do blokowania. Bez dodatkowych walidatorów digestów. Python/Django/Node/FastStream/Outbox wersje do udokumentowania w `VERSIONS.md` przez implementera po teście kompatybilności. Podstawowe komendy Go Task uruchamiane przez Docker. Brak CI i automatycznego deploy.

## ENV
`.env.example` tylko placeholdery; `.env` chmod 600, poza Git. Klucze: APP_DOMAIN,GRAFANA_DOMAIN,JAEGER_DOMAIN,KAFKA_UI_DOMAIN, DJANGO_SECRET_KEY, POSTGRES_DB,POSTGRES_USER,POSTGRES_PASSWORD, DATABASE_URL (lub składany z pól), KAFKA_BOOTSTRAP_SERVERS, OTEL_EXPORTER_OTLP_ENDPOINT, APP_VERSION, TLS_CERT_PATH,TLS_KEY_PATH, BASIC_AUTH_FILE. Nie duplikować sprzecznych wartości URL i pól. Pliki TLS i htpasswd poza Git, mount read-only; named volumes dla danych usług, konfiguracja repo może być kopiowana do image lub read-only mount. Nie expose portów wewnętrznych na hoście. Konfiguracja walidowana przez Pydantic Settings i jawne Django checks; env override YAML dla technicznej konfiguracji; DB override tylko dozwolonych business keys, od kolejnego zadania, snapshot per generacja.

## YAML — proponowane wartości
```yaml
workers:
  defaults:
    timeout_seconds: 60
    max_attempts: 3
    retry_delays_seconds: [5, 30]
    heartbeat_seconds: 10
    lease_seconds: 40
  domains:
    system:
      max_concurrency: 3
  task_overrides: {}
maintenance:
  lease_scan_seconds: 5
  job_retention_days: 30
  cleanup_interval_seconds: 86400
observability:
  retention_days: 7
  sampling_ratio: 1.0
messaging:
  retention_days: 7
  inbox_retention_days: 30
  published_outbox_retention_days: 30
```
Sprawdzić lease > heartbeat, retry delays wystarczające, timeout >0, concurrency <= partition budget; startup fail z czytelnym błędem bez sekretów. Brak reload infrastruktury. Powyższe czasy poza 7/30 dniami nie są osobno zatwierdzone.

## Startup
Postgres health -> backend entrypoint migrate -> web readiness. Worker/outbox/maintenance zależne od pomyślnego readiness DB+migrations, Kafka health dla konsumowania i publikowania; API nie czeka na Kafka dla health i zapisów Outbox. Migracje tylko w backend, jeden proces startowy (lock przy ewentualnym skalowaniu), fail-stop przy błędzie. Nie `flush`. Restart policy unless-stopped dla długotrwałych procesów, bez restart loop niepoprawnych migracji; operator diagnozuje. Init Kafka topics idempotent. Certyfikaty przygotowane przed startem proxy; 80 redirect HTTPS (wyjątek ACME challenge jeśli wybrany). Volumes: postgres_data,kafka_data,grafana_data,loki_data,prometheus_data,jaeger_data (trwały backend trace, wybrać kompatybilny wariant), telemetry jeśli wymagane. Nie używać down -v.

## Zasoby
12 GB RAM obejmuje środowisko graficzne VPS. Propozycja budżetu orientacyjnego: OS/desktop 1.5 GB, PostgreSQL 1 GB, Kafka 1.5 GB, backend+worker+publisher 1.5 GB, frontend/proxy 0.3 GB, telemetry 2.5 GB, rezerwa 3.7 GB. Zmierz docker stats, free, df, zużycie dysku, vCPU przed ustaleniem limitów; pamięć JVM i container limit spójne. Nie uruchamiać ciężkich testów/kompilacji równolegle z normalnym obciążeniem bez pomiarów. Limit log rotation i storage dla Kafka/telemetrii; alert przy 80% dysku (P). Brak lokalnego LLM.
