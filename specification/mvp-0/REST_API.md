# REST API v1 — kontrakt wykonawczy (P)
Canonical schema: [contracts/openapi.yaml](contracts/openapi.yaml). JSON UTF-8 snake_case, UTC ISO8601, UUID, standard DRF; błędy application/problem+json RFC 9457. Bez envelope, bez WS/SSE. URL bez trailing slash (wyłączyć automatyczne przekierowania POST). Same origin HTTPS, Basic Auth na proxy, brak tokenów w JS. Backend ufa wyłącznie proxy w izolowanej sieci. Mutacje wymagają ochrony CSRF/Origin (patrz SECURITY). Swagger pod /api/docs/, schema /api/schema/. Generowany klient TS nie edytowany ręcznie; drift sprawdzany lokalnie.

| Method | Path | Wynik |
|---|---|---|
| GET | /api/v1/system/health | 200 Health, także przy DOWN komponentu; 503 tylko gdy API nie jest gotowe |
| GET | /api/v1/system/csrf | 200 {csrf_token}; Set-Cookie; same origin |
| GET | /api/v1/system/links | 200 allowlisted HTTPS URLs do narzędzi |
| POST | /api/v1/system/diagnostics/jobs | 202 JobAccepted, Location |
| GET | /api/v1/system/jobs | 200 DRF page: count,next,previous,results |
| GET | /api/v1/system/jobs/{id} | 200 Job, 404 |
| GET | /api/v1/system/jobs/{id}/executions | 200 DRF page prób, sort attempt_number DESC |
| POST | /api/v1/system/jobs/{id}/retry | 202 JobAccepted, Location; 409 gdy nie FAILED/INTERRUPTED |

## Żądanie diagnostyczne
`Idempotency-Key: <UUID>` obowiązkowe dla mutacji; klucz generuje UI raz na intencję, zachowuje przy błędzie sieci. Body: `{"mode":"SUCCESS"}` lub `FAILURE_ONCE` (pierwsza próba generacji fail, potem success), `FAILURE_ALWAYS` (wyczerpanie retry). Brak dowolnego kodu/parametrów finansowych. `202 {"job_id":"uuid","generation":1,"status":"PENDING","status_url":"/api/v1/system/jobs/uuid"}`. Ten sam key+body zwraca zaakceptowany job (bieżący status może być inny niż w 202); inny body = 409. Retry ma pusty body `{}`, nowa generacja i nowy message_id, ten sam job_id. Diagnostyczny manual retry po FAILURE_ALWAYS przełącza tryb na SUCCESS wyłącznie jako jawna semantyka testowa; zachować oryginalny payload i zapis trybu efektywnego w config_snapshot. W przyszłości nie zmieniać danych wejściowych biznesowych przy retry.

## Listy i status
`?status=FAILED&page=1&page_size=20`; page_size 1..100, sort created_at DESC,id DESC. Nieprawidłowy filtr 400. Szczegóły job: pola wg OpenAPI (bez payloadu technicznego zawierającego sekrety), progress, step, timestamps, error_code/message, generation, attempts, trace_id najnowszej próby; trace URL zbudowany przez UI tylko z allowlisted base i poprawnego trace ID. Historia prób paginowana. Status jest odczytem bazy, nie offsetu Kafka.

## Health
`{"status":"DEGRADED","checked_at":"2026-12-03T19:00:00Z","version":"0.1.0","components":[{"name":"kafka","status":"DOWN","checked_at":"2026-12-03T19:00:00Z","detail":"Broker unavailable"}]}`. UP/DOWN/DEGRADED/UNKNOWN; stale >30 s -> UNKNOWN (P). Bez fałszywych zielonych statusów. Readiness oddzielnie wewnętrzne `/health/live` i `/health/ready`; readiness backendu wymaga DB i migracji, nie Kafka (Outbox przyjmuje zadania podczas awarii brokera). Brak DB -> 503 dla operacji. Worker/publisher readiness oddzielnie. Health endpoint limit czasu na probe, bez blokowania długą siecią. UI pokazuje błąd API jako niedostępność, a nie wszystkie komponenty DOWN.

## Błędy
`{"type":"urn:traiding:error:job-not-retryable","title":"Job not retryable","status":409,"detail":"Only FAILED or INTERRUPTED jobs may be retried.","trace_id":"...","errors":[{"field":"mode","code":"invalid_choice","message":"..."}]}`. errors opcjonalne. 400 VALIDATION_ERROR, 401 proxy, 403 CSRF/Origin, 404 JOB_NOT_FOUND, 409 JOB_NOT_RETRYABLE/IDEMPOTENCY_CONFLICT, 429 RATE_LIMITED, 503 DEPENDENCY_UNAVAILABLE, 500 INTERNAL_ERROR. Proxy errors mogą nie być JSON: UI bezpieczny fallback. `X-Trace-ID` jeśli dostępny, `Cache-Control: no-store` dla jobs/health; retry-after dla 429/503 jeśli znany. Nie zwracamy stack trace.

## Polling (P)
Aktywny job 2 s przez 10 s, potem 5 s do 60 s, potem 10 s; po terminalnym statusie stop. Health 10 s, lista 10 s gdy widoczna i aktywne joby, ręczne odświeżenie zawsze. Hidden tab pauzuje, po focus revalidate; błąd sieci exponential backoff do 30 s; nie resetuje job. Abort request przy unmount, dedup query; invalidation po mutation, zachować ostatni snapshot oznaczony stale. Brak pollingu giełdowego w MVP-0.
