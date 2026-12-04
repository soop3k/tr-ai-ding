# Wymagania MVP-0
| ID | Wymaganie | Weryfikacja |
|---|---|---|
| F01 | Jeden compose.yml, wszystkie runtime i instalacje zależności w Dockerze; ręczne wdrożenie | AC01–03 |
| F02 | Dostęp z innego urządzenia przez HTTPS i Basic Auth; izolacja portów | AC04 |
| F03 | Pełne menu i Design System, ekran diagnostyczny, placeholder Backtesting | AC05 |
| F04 | REST health, jobs list/detail/history, create diagnostic, retry; Swagger i klient TS | AC06–07 |
| F05 | Atomowy zapis job + Outbox, asynchroniczne wykonanie FastStream | AC08 |
| F06 | Inbox dedup, bezpieczne ack, brak DLQ, prosty retry | AC09–10 |
| F07 | Heartbeat, timeout, ręczne odzyskiwanie INTERRUPTED, historia prób | AC11 |
| F08 | Trace REST→Outbox→Kafka→worker, centralne logi, metryki, Kafka UI | AC12 |
| F09 | Retencja telemetrii 7 dni, technicznych terminalnych jobs 30 dni | AC13 |
| F10 | Clean Architecture, ścisłe granice, konfiguracja hybrydowa i manual DI | AC14 |
| F11 | Testcontainers, BDD, coverage, typowanie, audyt | AC15 |
| F12 | Wszystkie zadania aplikacyjne przez CrewAI Flows, w MVP-0 wyłącznie deterministyczne kroki Python; wspólny monitoring wykonania | AC17 |
| F13 | Przyrost 0A, obowiązkowy Agent Framework Review, następnie 0B po akceptacji | AC18 |

Wymagania F01–F13 dotyczą pełnego MVP-0; przyrosty zakresu opisują stage-a/ i stage-b/.

## Niefunkcjonalne
- Brak obietnicy HA: pojedynczy VPS, pojedynczy broker i baza; restart może spowodować niedostępność. Backup odłożony świadomie. Nie używać do danych finansowych, których utrata jest nieakceptowalna.
- Bez danych biznesowych i sztucznych statusów w realnym UI. Status UNKNOWN jeżeli brak aktualnych pomiarów.
- Atomowość dotyczy DB, dostarczenie Kafka at-least-once; dedup efektów DB. Kolejność tylko w obrębie partycji.
- Ograniczony rozmiar payloadu i logów; brak sekretów. Czas UTC w DB/API, Europe/Warsaw w UI.
- Proponowany budżet testowy: 20 jobów diagnostycznych, brak utraty/duplikatów, przeglądarka responsywna; obserwować zużycie VPS zamiast obiecywać SLA.
