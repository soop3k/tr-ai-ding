# Rejestr zatwierdzonych decyzji
Wszystkie pozycje A są zatwierdzone przez użytkownika podczas warsztatu. P = proponowany detal wykonawczy, nie osobna zgoda; G = bramka PoC.

| ID | Obszar | Decyzja | Status |
|---|---|---|---|
| D01 | Repo | Monorepo, GitHub | A |
| D02 | Środowisko | Jeden VPS DEV + deployment, 12 GB RAM; jeden compose.yml | A |
| D03 | Dostęp | Własna domena, HTTPS, Nginx Basic Auth, bez profili | A |
| D04 | Observability | OpenTelemetry, Jaeger, Prometheus, Grafana, Loki, Kafbat UI; 7 dni; od MVP-1 oczyszczone prompty i odpowiedzi LLM | A |
| D05 | Backend | Django + DRF, modularny monolit, Clean Architecture | A |
| D06 | Granice | Hybrydowa komunikacja Python/Kafka, ścisła własność danych | A |
| D07 | Messaging | Commands i Events, JSON + Pydantic, topiki per domena | A |
| D08 | Niezawodność | python-outbox-core po PoC, Inbox, proste retry bez DLQ | A/G |
| D09 | DB | PostgreSQL public, prefiksy domen, UUID/BIGINT, migracje przy starcie backendu | A |
| D10 | Workery | Per domena, AsyncIO, wspólny Job Registry | A |
| D11 | REST | DRF bez envelope, Problem Details, OpenAPI/Swagger, generowany klient TS, polling adaptacyjny | A |
| D12 | Config | ENV + YAML + DB; .env poza Git; biznesowa dynamicznie, infrastruktura po restarcie | A |
| D13 | Testy | Testcontainers dla infrastruktury, BDD istotnych procesów, coverage Domain/Use Cases 90%, backend 80% | A |
| D14 | Quality | Lokalna kontrola strict, bez GitHub Actions; deployment ręczny | A |
| D15 | Pakiety | pip + pip-tools/PyPI, npm + lockfile; wspólny obraz backendu | A |
| D16 | Trwałość | Named Volumes; backup później; przerwane zadania ponawiane ręcznie | A |
| D17 | Kod | Pełna struktura Clean Architecture, Manual DI, Composition Root, moduły przyrostowo | A |
| D18 | Shared | Unit of Work port + Django adapter; opcjonalne mixiny; jobs osobny moduł | A |
| D19 | Wykonanie | FastStream + Kafka; APScheduler od MVP-3; jobs nie jest silnikiem kolejkowym | A/G |
| D20 | Worker policy | Globalne timeout/retry z override per typ; heartbeat; współbieżność per domena | A |
| D21 | UI | Pełny AppShell, pełna diagnostyka, subdomeny Grafana/Jaeger/Kafbat | A |
| D22 | Historia | Wszystkie próby; ten sam Job ID przy ręcznym retry, nowy Message ID; 30 dni dla zakończonych zadań technicznych | A |
| D23 | PoC | Niepowodzenie = przedstaw problem i alternatywy do zatwierdzenia | A |
| D24 | UI transport | Wyłącznie REST; bez WebSocket/SSE, bez dostępu UI do brokera/DB | A |
| D25 | Frontend | React, TypeScript, Vite, Dark Navy, compact, fixed, PL, brak ticker/profili | A |
| D26 | Przyrosty MVP-0 | 0A minimalny vertical slice, następnie obowiązkowy Agent Framework Review z akceptacją użytkownika, potem 0B pełny fundament | A |
| D27 | Orkiestracja | Wszystkie zadania aplikacyjne przez CrewAI Flow od 0A; Python-only bez LLM w MVP-0; POC04 i wspólna historia kroków | A/G |
| D28 | Development task runner | Go Task v3 zamiast Makefile; wspólne zadania Python/Django, React/TypeScript, Docker i testy w kontenerach | A |

| D29 | Obrazy Docker | Wersjonowane tagi wystarczają; bez `latest`. Brak obowiązku SHA256 digest, immutable tags i binarnie identycznych buildów; zachować lockfiles, buildy i security checks | A (2026-12-07) |

## Detale P / G
- P: ścieżki REST, nazwy technicznych topików, domyślne czasy, kody błędów, lease/fencing, polityka retencji Kafka/Inbox/Outbox, UI-00, wersjonowanie konfiguracji, mechanizm TLS i minimalny zestaw kontenerów pomocniczych opisane dalej.
- G: kompatybilność Python/Django/FastStream/python-outbox-core i semantyka ack, retry, transakcji, nagłówków i trace. Wersje nie są jeszcze wybrane ani zweryfikowane. Nie obiecujemy exactly-once dla zewnętrznych efektów.
- Otwarte informacje wdrożeniowe: domena i subdomeny, DNS, vCPU, wolny dysk, istniejące porty/proxy na VPS, dostęp do prywatnego GitHub. Nie są wymagane do przygotowania kodu; do odbioru zdalnego tak. Nie zapisuj sekretów w dokumentacji.

## Doprecyzowanie odbioru observability (2026-12-07)
D04 pozostaje bez zmian w zakresie funkcji i retencji. Weryfikacja minimalna: wspólny smoke rzeczywistej ścieżki POC03/T14, T23 jako kontrola konfiguracji i storage. Bez dodatkowych testów observability (fault injection eksportera, osobny restart telemetrii, test cleanup/retencji w czasie, stress/soak, test każdego panelu i metryki). Pozostałe wymagania funkcjonalne, testy transakcyjności, bezpieczeństwo i bramki jakości zachowane. Uzgodnić starsze OpenSpec/plany z aktualną specyfikacją, nie powtarzać poprawnych wyników ani restartować implementacji.

## Doprecyzowanie PoC i kolejności dostawy (2026-12-08)
PoC potwierdza minimalną zdolność technologii istniejącym adekwatnym testem lub rzeczywistym smoke na autoryzowanym stosie developerskim. Nie wymagamy oddzielnych harnessów ani duplikowania testów produktu. B1 nie blokuje całego B2–B5; obowiązują rzeczywiste zależności techniczne, jawne G1/G2 i pełny odbiór 0B. Normalna przebudowa nieaktualnego obrazu aplikacji i start brakujących usług są dozwolone w autoryzowanym środowisku bez utraty danych. Szczegóły: POC.md i stage-b/IMPLEMENTATION_PLAN.md. Zachować obowiązkowe wymagania niezawodności, bezpieczeństwa i regresji; nie deklarować PASS bez dowodu.

## Framework 2.0 (2026-12-08)
Jedna akceptacja OpenSpec i planu; jeden odbiór funkcjonalności i końcowy odbiór MVP. Bez trybów FAST/STANDARD/STRICT i osobnych bramek zadań. Dotychczasowe akceptacje, zakończony AFR, wymagania produktu, bezpieczeństwa, testów i odbioru pozostają ważne. Starsze nazwy G1/G2 i QG-1/2/3 w historii oznaczają poprzedni proces, nie dodatkowe etapy. Szczegóły: AGENTS.md oraz .agents/skills/openspec-omx/SKILL.md.

## Uproszczenie procesu developmentu (2026-12-11)

Natywne Codex/OMX i OpenSpec bez własnych QG, obowiązkowego Team, dodatkowych pętli naprawczych ani raportów procesowych. Pozostaje akceptacja nowego zakresu i planu, wymagane testy i niezależny review oraz odbiór funkcjonalności i MVP. Wykorzystywać ważne dowody zamiast powtarzać kontrole. Starsze instrukcje procesowe, bramki G1/G2/QG-1/2/3 i Framework 2.0 są historyczne i nie stanowią dodatkowych warunków realizacji; nie otwierać ponownie zakończonego AFR, wcześniejszych odbiorów ani zweryfikowanych PoC. Nie zmienia to wymagań produktu, zależności technicznych i obowiązkowych kontroli. Aktualne reguły: AGENTS.md.
