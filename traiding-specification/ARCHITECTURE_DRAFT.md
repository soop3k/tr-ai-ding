# UWAGA — szkic historyczny
Decyzje zatwierdzone dla fundamentu znajdują się w [mvp-0/DECISIONS.md](mvp-0/DECISIONS.md) i mają pierwszeństwo. Pozostałe etapy nadal do warsztatu.

# Architektura — propozycja do uzgodnienia

## Ustalone przez użytkownika
React, Django + DRF, Python, pip/PyPI, PostgreSQL, Kafka, Docker/Compose, CrewAI, abstrahowany dostęp do LLM, Python scheduler, logi i trace. UI tylko REST. Wszystkie komponenty instalowane i uruchamiane kontenerowo.

## Propozycja
Monorepo, modularny monolit Django, osobne procesy API, worker i scheduler z jednego obrazu backendu. React build serwowany przez reverse proxy (np. Nginx); API same-origin. PostgreSQL jako źródło prawdy, pgvector w MVP-6. Kafka KRaft jako transport zdarzeń, nie baza. Scheduler APScheduler jako osobny pojedynczy proces, trwały rejestr wykonań i blokada duplikatów. LLM Router: interfejs aplikacyjny nad np. LiteLLM, adapter lokalnego modelu przez endpoint OpenAI-compatible lub dedykowaną fasadę. Wybór konkretnych bibliotek i wersji dopiero w warsztacie.

## Przepływ
React → REST → Django → PostgreSQL (dane + outbox w jednej transakcji) → publisher → Kafka → consumer/worker → Python/CrewAI → PostgreSQL + outbox → Kafka. UI odczytuje wyniki przez REST. Asynchroniczne POST zwraca 202 + jobId. Kafka at-least-once: idempotencja, deduplikacja, retry, DLQ, korelacja, bez obietnicy exactly-once. Proponowana koperta: event_id, event_type, schema_version, occurred_at, correlation_id, causation_id, traceparent, aggregate_id, payload. Partycjonowanie według domenowego aggregate_id.

## Granice odpowiedzialności
Python: OHLCV, wskaźniki, formacje, warunki strategii, rozmiar, SL/TP i walidacja, koszty, wykonania Paper/Shadow, P&L, metryki, wyszukiwanie liczbowe. CrewAI: interpretacja kontekstu, uzasadnienia, kontrargumenty, synteza propozycji, wpływ informacji, post-trade. LLM nie zapisuje samodzielnie transakcji i nie omija reguł ryzyka. Wszystkie rekomendacje BUY/SHORT wymagają zwalidowanego SL/TP. Real wyłącznie ewidencja ręczna.

## Obserwowalność
Propozycja OpenTelemetry + Jaeger (trace), ustrukturyzowane JSON logs stdout (correlation_id, run_id, event_id), opcjonalnie Loki/Grafana/Prometheus po wyborze zakresu. Propagacja trace przez REST i Kafka, logi bez sekretów. Health i readiness, test połączenia, retry, trwała historia zadań.

## Otwarte
Topologia VPS, domena/TLS, auth, broker Kafka i klient Python, scheduler, narzędzia telemetryczne, CI, backup, dostawca danych, modele i budżet. Niezweryfikowane wersje i kompatybilność bibliotek. Szczegółowe tabele i API są kandydatami do zatwierdzenia, nie kontraktem.
