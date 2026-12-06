# PostgreSQL — model logiczny MVP-0 (P)
Jedna baza, schema public. UUID v4 aplikacyjne dla job/message/execution; BIGINT identity dla technicznych rekordów o dużej liczności. UTC TIMESTAMPTZ, JSONB tylko dla ustrukturyzowanych kontraktów, nie sekretów. Fizyczna tabela Outbox zależy od PoC biblioteki; nie narzucać jej niekompatybilnego schematu.

## jobs_job
| Kolumna | Typ | Ograniczenia / znaczenie |
|---|---|---|
| id | UUID | PK |
| job_type | varchar(64) | SYSTEM_DIAGNOSTIC |
| status | varchar(16) | PENDING/RUNNING/RETRYING/COMPLETED/FAILED/INTERRUPTED |
| payload | jsonb | mode SUCCESS/FAILURE_ONCE/FAILURE_ALWAYS |
| result | jsonb | nullable, tylko COMPLETED |
| progress | smallint | 0..100 |
| current_step | varchar(64) | nullable |
| correlation_id | UUID | not null |
| active_message_id | UUID | not null, obecna generacja polecenia |
| generation | integer | >=1, rośnie przy manual retry |
| attempt_count | integer | >=0, globalnie w ramach job |
| created_at, updated_at | timestamptz | not null |
| started_at, finished_at | timestamptz | nullable, bieżąca generacja |
| heartbeat_at, lease_until | timestamptz | nullable, tylko RUNNING |
| worker_id | varchar(128) | nullable |
| active_execution_id | UUID | nullable, fencing token |
| error_code, error_message | varchar(64), varchar(512) | nullable, oczyszczone |
| request_idempotency_key | UUID | unique, not null |
| request_hash | char(64) | hash kanonicznego requestu |
| config_snapshot | jsonb | immutable w ramach generacji, polityka wykonania |
Indeksy: (status, lease_until), (created_at DESC,id), (status,finished_at), correlation_id. CHECK progress 0..100, terminalny finished_at not null, COMPLETED progress=100 i result not null, inne result null; stan RUNNING wymaga lease i active_execution_id. Unikalność request key. Zakaz dowolnego update statusu poza use case.

## jobs_execution
| Kolumna | Typ | Ograniczenia |
|---|---|---|
| id | UUID | PK |
| job_id | UUID | FK jobs_job, CASCADE tylko przy retencji |
| generation | int | >=1 |
| attempt_number | int | >=1, globalny numer próby |
| attempt_in_generation | int | >=1 |
| message_id | UUID | not null |
| trigger | varchar(16) | INITIAL/AUTO_RETRY/MANUAL_RETRY |
| status | varchar(16) | RUNNING/COMPLETED/FAILED/INTERRUPTED |
| worker_id | varchar(128) | not null |
| started_at, finished_at, heartbeat_at | timestamptz | finished nullable |
| trace_id | char(32) | nullable jeśli telemetry niedostępna |
| error_code, error_message | varchar(64), varchar(512) | nullable, sanitized |
| duration_ms | bigint | nullable, >=0 |
UNIQUE(job_id,attempt_number), UNIQUE(job_id,generation,attempt_in_generation); partial unique job_id WHERE status='RUNNING'. Próby terminalne nie są nadpisywane. Wynik należy do job; execution opisuje próbę.

## messaging_inbox
| Kolumna | Typ | Ograniczenia |
|---|---|---|
| id | bigint | PK |
| message_id | UUID | not null |
| consumer_name | varchar(128) | not null, stabilna logical handler identity |
| processed_at | timestamptz | not null |
| outcome | varchar(16) | COMPLETED/FAILED/IGNORED/RETRIED |
UNIQUE(message_id,consumer_name), index processed_at. Zapis terminalnego efektu, Inbox i event Outbox w jednej transakcji. Claim RUNNING chroni przed współbieżnością przed finalnym Inbox. Nie oznaczać wiadomości jako obsłużonej przed wynikiem.

## messaging_outbox — wymagany kontrakt logiczny
message_id UUID unique; topic, message_key, payload JSONB, headers, created_at, published_at nullable, attempts, last_error, claim/lease jeśli potrzebne. Publisher potwierdza zapis jako wysłany wyłącznie po ack brokera. Awaria pomiędzy ack i DB może zdublować komunikat. Niewysłane rekordy pozostają dostępne do ograniczonej ponownej publikacji; MVP-0 nie wymaga pola `available_at` ani delayed retry. Niewysłane rekordy nigdy nie są usuwane przez retencję. Nie implementować zastępczego Outbox bez zgody.

## jobs_retry_request (P)
Idempotencja HTTP retry: key UUID PK, job_id FK, generation int, response JSONB, created_at. Ten sam key+job zwraca aktualnie zaakceptowaną generację bez nowego polecenia, konflikt dla innego job. Usuwane z jobem. Dla create idempotencja w jobs_job.

## system_component_status (P)
component varchar(64) PK, status UP/DOWN/DEGRADED/UNKNOWN, checked_at, detail sanitized, latency_ms nullable. Heartbeat procesów niezależny od heartbeat zadań. Health nie generuje nowego job. Konfiguracja biznesowa w PostgreSQL od etapów, które jej potrzebują; brak pustej tabeli settings w MVP-0.

## Retencja (P, poza zatwierdzonymi 30 dniami)
Terminalne joby COMPLETED/FAILED/INTERRUPTED po 30 dniach od finished_at i bez niewysłanych powiązanych komunikatów; usuwanie partiami, kaskada execution/retry request. Kafka retencja 7 dni i limit rozmiaru do ustalenia po pomiarach. Inbox oraz opublikowany Outbox >=30 dni od processed/published i nie krócej niż maksymalny okres replay/retry; starszych komunikatów nie wolno arbitralnie replayować. Job nieistniejący lub stara generacja = no-op, zapis diagnostyczny; nigdy nie tworzyć job z Kafka. Przyszłe biznesowe dane nie podlegają tej retencji. Cleanup nie zastępuje backupu. Test z zamrożonym clock.
