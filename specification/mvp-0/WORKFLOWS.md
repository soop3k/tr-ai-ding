# Przepływy i stan wykonania (P)
## WF-01 — test komunikacji
1. UI POST z Idempotency-Key; API waliduje, w UoW tworzy PENDING + command w Outbox. 202 po commit, również jeśli broker offline.
2. Publisher odczytuje due records; publikuje z trace headers i potwierdza w DB po broker ack. Restart może powtórzyć publikację.
3. FastStream handler waliduje envelope; w krótkiej transakcji sprawdza Inbox, job generation/status/active_message_id, blokuje job, tworzy RUNNING execution, lease i fencing token. Commit.
4. FastStream wywołuje CrewAI Flow, który uruchamia jeden niezależny krok Python (bez LLM). Krok wykonuje nieszkodliwą deterministyczną operację: checksum SHA-256 tekstu `traiding-mvp0` (UTF-8, bez newline), bez LLM. Raportuje krok i heartbeat poza długą transakcją. SUCCESS -> result `{ "check":"SHA256", "checksum":"..." }`.
5. W krótkiej UoW z warunkiem active_execution_id/generation i ważnym lease: update execution COMPLETED, job COMPLETED, progress=100, result, insert Inbox, terminal event Outbox. Commit i dopiero ack. UI polling pokazuje wynik.

## WF-02 — błąd
FAILURE_ONCE: błąd DIAGNOSTIC_SIMULATED na pierwszej próbie generacji, następna sukces. FAILURE_ALWAYS: każda próba fail. P: 3 próby łącznie, ograniczone kolejne próby bez wymogu delayed retry, timeout 60 s; konfigurowalne per typ. Timeout klasyfikowany transient tylko jeśli poprzednie wykonanie odcięte fencingiem. Retry atomowo kończy execution FAILED, job RETRYING, nowy command Outbox, Inbox dla starego message. Po wyczerpaniu -> FAILED, event, brak DLQ. Błędy trwałe -> FAILED bez retry. Error code i message sanitized.

## WF-03 — awaria workera
Heartbeat 10 s; lease 40 s, kontrola co 5 s (P). Claim i renew w transakcjach z row lock/conditional update, clock DB. Lease reaper oznacza wygasły RUNNING jako INTERRUPTED, kończy execution, czyści token, zapisuje event. Nie wysyła nowego command. Ponowne dostarczenie starego command po utracie lease nie uruchamia nowej próby; ack po trwałym INTERRUPTED. Zakończenie starej próby po utracie lease odrzucone (fencing). Heartbeat może działać tylko w ramach aktywnej próby; timeout nie może być przedłużany przez heartbeat. Graceful shutdown: stop intake, drain do limitu, reszta INTERRUPTED lub lease expiry. Nie utożsamiać redelivery z automatycznym restartem job.

## WF-04 — manual retry
Tylko FAILED/INTERRUPTED. Lock job, idempotency key check, generation++, active_message_id=new UUID, reset progress/result/error/lease, PENDING, snapshot effective mode SUCCESS w diagnostyce; zachowaj historię i original payload. Nowa próba globalny numer+1, in_generation=1. Old command no-op. Współbieżne retry -> jedno 202, inne 409 (ten sam key replay). COMPLETED nigdy nie ponawiać; nowy test tworzy nowy job.

## Przejścia
| From | To | Warunek |
|---|---|---|
| PENDING/RETRYING | RUNNING | poprawny command, claim |
| RUNNING | COMPLETED | poprawny wynik + UoW |
| RUNNING | RETRYING | transient, pozostałe próby |
| RUNNING | FAILED | trwały/wyczerpane próby |
| RUNNING | INTERRUPTED | lease expiry/shutdown |
| FAILED/INTERRUPTED | PENDING | ręczne retry, nowa generacja |
Nie ma innych przejść. PENDING może oczekiwać na broker, sygnalizować wiek; nie oznaczać jako INTERRUPTED tylko dlatego, że publisher nie działa. Brak anulowania w MVP-0.

## WF-05 — retencja i health
Techniczna pętla maintenance aktualizuje health snapshot i egzekwuje lease expiry jako mechanizmy infrastrukturalne; zaplanowane zadanie aplikacyjne cleanup przechodzi przez CrewAI Flow Python-only i usuwa terminalne joby >30 dni zgodnie z DATABASE. Uruchomienie cleanup także po restarcie, pojedynczy właściciel przez lock. Telemetria 7 dni niezależnie. Bez schedulera biznesowego. Awaria telemetry nie wycofuje wyniku biznesowego; stan DEGRADED.
