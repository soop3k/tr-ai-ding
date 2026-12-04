# Plan 0A — pakiety przyrostowe

| ID | Zakres wspólnych pakietów | Zależności | Wynik |
|---|---|---|---|
| A0 | P0: skeleton, lockfiles, Compose, Taskfile i konfiguracja testów | — | Build/checks |
| A1 | P1: PostgreSQL, Kafka, DRF, health, proxy | A0 | Izolowany startup |
| A2 | P2: podstawowe POC01–04 | A1 | Dowody atomicity, dedup, ack, Flow i trace |
| A3 | P3/P4: minimalne jobs, outbox/inbox, worker i Flow | A2 | Trwały wynik, podstawowy retry/timeout i bezpieczeństwo prób |
| A4 | P5: create/status/result REST i kontrakty dla zakresu | A3 | Rzeczywiste endpointy |
| A5 | P6: prosty React diagnostic UI | A4 | Polling i wynik |
| A6 | P7: podstawowa korelacja OTel/Jaeger | A2–A4 | Trace end-to-end |
| A7 | Regresja 0A, dowody i odbiór | A3–A6 | Kryteria 0A |
| AFR | Agent Framework Review | A7 | Jawna akceptacja przed 0B |

A2 może dzielić PoC na odrębne zmiany w zależności od kontraktów; każde konieczne PoC musi przejść przed zależnym kodem. A5/A6 mogą być równoległe po ustabilizowaniu kontraktów. Każda zmiana ma OpenSpec i odrębny plan z G1/G2, niezależne testy/review oraz QG-1/QG-2. Zachowuj istniejącą implementację. Przed pierwszym wykonaniem zapisz identyfikator sesji Codexa i bazową rewizję; nie wymagaj nowego systemu logowania.

A0: zintegrować istniejący scaffold z Go Task v3 wg [kontraktu runnerów](../../../tasks/README.md). Zweryfikować i zastąpić istniejące targety Makefile bez utraty funkcji, wykonać rzeczywiste build/checks dla zakresu A0, nie uruchamiać niezaimplementowanych testów jako PASS.

A0 musi wdrożyć i zweryfikować właściwy zakres [BUILD_AND_TEST.md](../BUILD_AND_TEST.md): Dockerfile runtime/check targets, lockfiles, Compose checks profile, cache, Taskfile i rzeczywisty scripts/check-scaffold.sh. A5/A7 uzupełniają właściwe testy przeglądarkowe i izolację. Zachować istniejące lokalne A0 i uzgodnić zmiany planu; wymagane rzeczywiste buildy.
