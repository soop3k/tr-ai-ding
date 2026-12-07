# Testy i kontrola jakości
Lokalnie na VPS, wszystko w Dockerze, brak GitHub Actions. pytest, pytest-django, pytest-bdd, Testcontainers PostgreSQL/Kafka dla wszystkich testów infrastrukturalnych, Vitest/Playwright frontend. W E2E uruchamiać izolowany stos aplikacji w kontenerach testowych, nie używać działającej bazy. Testcontainers wymaga dostępu do Docker daemon: tylko zaufany runner testowy, nigdy runtime API/worker; izolować nazwy sieci/volumes/porty. Nie montować socketu w produkcji.

| ID | Rodzaj | Scenariusz / oczekiwany rezultat |
|---|---|---|
| T01 | unit | Wszystkie dozwolone i niedozwolone przejścia stanów, progress, generation, fencing |
| T02 | unit | Policy validation, retries 3 attempts, timeout, heartbeat, fake clock |
| T03 | integration | Job + Outbox atomic; wymuszony rollback obu |
| T04 | integration | Broker offline: 202 PENDING, restart publisher dostarcza po przywróceniu |
| T05 | integration | Crash po ack przed published_at: duplikat, tylko jeden efekt DB |
| T06 | integration | Powtórne dostarczenie i równoległy claim nie tworzą drugiej próby |
| T07 | integration | Crash po DB commit przed offset commit: inbox dedup |
| T08 | integration | FAILURE_ONCE: 2 executions, final COMPLETED; FAILURE_ALWAYS: 3, FAILED; brak DLQ |
| T09 | integration | Worker kill/lease expiry: INTERRUPTED, brak auto restartu, manual retry same Job ID new generation/message; stale result rejected |
| T10 | integration | Rebalance i równoległe partycje: nie commitować przez lukę |
| T11 | API contract | Wszystkie endpointy, 202/Location, idempotency replay/conflict, 404/409, Problem Details, paginacja |
| T12 | API/security | HTTPS proxy Basic Auth, CSRF/Origin, brak dostępności portów DB/Kafka, secret masking |
| T13 | integration | Retencja 30 dni: terminalne i bez pending outbox usuwane, aktywne nie; Inbox nadal chroni replay |
| T14 | smoke | Jeden wspólny rzeczywisty job: trace REST→Outbox→Kafka→worker→Flow w Jaeger; w 0B powiązany log Loki, metryki Prometheus, dostępne Grafana/Kafbat. Wykorzystaj ten sam job i dowody z POC03/T17. |
| T15 | architecture | Zakazane importy Django w Domain, cross-module ORM i adapterów; composition root wiring |
| T16 | UI unit | Loading/empty/stale/error, disabled, adaptive polling, cancellation, safe URL |
| T17 | E2E | AppShell → diagnostyka → create → status/result → historia/trace; refresh page |
| T18 | E2E | Symuluj błąd → FAILED → manual retry; double click nie duplikuje; network error zachowuje key |
| T19 | integration | Invalid message schema, trwały błąd, log bez secret, bez DLQ |
| T20 | system | Restart bez down -v: trwałość DB/Kafka, migrate failure blocks runtime; bez osobnego testu restartu telemetrii |
| T21 | contract | JSON Schema/Pydantic roundtrip; OpenAPI zgodne z runtime; regenerated TS bez diff; strict compilation |
| T22 | system | 20 jobów: kontrola limitów i brak utraty; jeden odczyt RAM/CPU/dysk, bez osobnego testu wydajności monitoringu |
| T23 | config | Sprawdź skonfigurowane trwałe storage i retencję 7d Jaeger/Loki/Prometheus oraz log rotation. Bez osobnego testu mechanizmu cleanup, oczekiwania na wygaśnięcie czy skracania retencji na potrzeby testu. |
| T24 | integration | CrewAI Flow Python-only: rzeczywisty krok SHA256, brak LLM/kluczy, ślad kroku, timeout/błąd, wynik przez UoW; handler nie omija Flow |
| T25 | integration | Flow retry/recovery, trwałe wykonania kroków, brak stale writes i podwójnego efektu; korelacja z job execution |

Zakres testów 0A: [kryteria etapu](stage-a/ACCEPTANCE_CRITERIA.md). 0B: pełne T01–T25 oraz regresja 0A. Coverage 90/80 obowiązuje dla zaimplementowanego zakresu już w 0A; nie oznacza odbioru brakujących funkcji. Ewaluacja Codexa jest osobna od testów aplikacji: [Agent Framework Review](stage-a/AGENT_FRAMEWORK_REVIEW.md).

## Odbiór observability — minimum
T14 i POC03 korzystają z jednego wspólnego smoke testu rzeczywistego joba (w 0A podstawowy trace, w 0B uzupełnienie brakujących komponentów). T23 to kontrola konfiguracji i uruchomienia storage, nie dodatkowy test integracyjny. Wystarczy jeden rzeczywisty trace, powiązany log, odczyt metryk i dostęp do wymaganych narzędzi; nie testować każdej kombinacji spanów, metryki, panelu, awarii eksportera, restartu telemetrii ani cleanup dostawców. Nie tworzyć dodatkowych scenariuszy, harnessów, raportów, walidatorów czy screenshotów observability. Zachować zatwierdzone funkcje, konfigurację retencji, zabezpieczenia i pozostałe testy produktu; reagować na rzeczywiste błędy ujawnione podczas zwykłego uruchomienia. Jeżeli istniejące testy obejmują powyższy odbiór, użyć ich wyniku bez powtórzeń; nie przebudowywać działającego kodu dla samej weryfikacji. Ta reguła zastępuje wcześniejsze rozbudowane wymagania dowodowe dla observability, nie upoważnia do oznaczania niewykonanych testów jako PASS.

## Gates
90% line coverage w domain + application/use_cases (raport osobno dla obu), 80% backend ogółem; wyłączenia wyłącznie generowane migracje/artefakty, udokumentowane. Ruff lint/format check, mypy + django-stubs, ESLint, Prettier, TS strict, pip-audit/npm audit, pre-commit. Krytyczne nieusunięte podatności blokują odbiór lub wymagają jawnej zgody. Nie obniżać coverage przez wyłączenia. BDD w `tests/features/system.feature` — scenariusze do zaimplementowania, nie testy już wykonane. Go Task v3 zamiast Makefile: `task quality:check`, `task test:unit`, `task test:integration`, `task test:bdd`, `task test:e2e`, `task test:contracts`, `task check`; runnerzy w Dockerze. Kontrakt integracyjny w ../../tasks/README.md. Pełne zadania wdrażać przyrostowo; brak runnera blokuje wymagany check. Brak płatnych LLM i prawdziwych danych w testach MVP-0.
