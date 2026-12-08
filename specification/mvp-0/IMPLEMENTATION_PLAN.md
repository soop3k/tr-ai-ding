# Plan implementacji dla agentów
Wykonuj przyrostowo wg planu 0A/0B, małe logiczne commity na jednym branchu MVP, nie zaczynaj kolejnego MVP. Wszystkie prace na zatwierdzonym monorepo. Przed każdą zmianą: przeczytaj DECISIONS i kontrakty, sprawdź istniejący kod, przygotuj plan, testy i kryteria. OpenSpec change per pakiet lub zgodnie z ustalonym workflow. Po końcowej akceptacji MVP parent wykonuje commit i push na branch MVP bez dodatkowej zgody, wg .agents/workflows/delegation.md. Merge i deployment wymagają oddzielnej zgody.

| Pakiet | Zadania | Zależność | Odbiór |
|---|---|---|---|
| P0 | Minimalny działający React + Django health przez proxy, Docker, env, lockfiles i niezbędne runnery | brak | rzeczywista strona i HTTP + native build |
| P1 | PostgreSQL, Kafka KRaft, Django DRF, health, migration readiness, reverse proxy skeleton | P0 | isolated startup |
| P2 | POC01–04: minimalne docelowe moduły runtime Outbox, FastStream, Inbox, tracing, CrewAI; istniejący adekwatny test lub rzeczywisty smoke | P1 | raport PASS albo stop/approval |
| P3 | Domain/application jobs, UoW, repositories, migrations, Inbox, HTTP idempotency | odpowiednie zdolności POC01/02 | unit+integration T01–T07 |
| P4 | system commands/events, CrewAI Flow, worker policies, heartbeat/lease/fencing, maintenance/retention | P3 | T08–T10,T13,T19 |
| P5 | REST contracts, CSRF/Origin, Swagger, generated TS, health/links | P3/P4 | T11,T12,T21 |
| P6 | AppShell, UI-00, placeholder, polling, error states, E2E | P5 | T16–T18 |
| P7 | pełny observability, dashboards, log pipeline, retention, TLS i subdomeny | działający job i odpowiednie interfejsy P5; POC03 podczas P7 | T14,T23, AC04/12 |
| P8 | testy całości, zasoby VPS, restart, dokumentacja, manual deployment | P4–P7 | T20,T22, wszystkie AC |

## Kolejność przyrostów
Pakiety P0–P8 pozostają identyfikatorami obszarów, nie są niepodzielnymi jednostkami. [Plan 0A](stage-a/IMPLEMENTATION_PLAN.md) realizuje podzbiór P0–P7 w kolejności zależności; [plan 0B](stage-b/IMPLEMENTATION_PLAN.md) uzupełnia ich pozostały zakres i P8. Minimalna zdolność POC04 CrewAI Flow obowiązkowa przed faktycznie zależną implementacją. P2/B1 nie jest zbiorczą bramką implementacji; szczegóły w POC.md i planie 0B. Zachować wymagane testy produktu i odbiór. Nie uznawaj całego P3/P4/P5/P6/P7 za zakończony na podstawie minimalnego przyrostu. Przed 0B wymagany odbiór 0A oraz zatwierdzenie [Agent Framework Review](stage-a/AGENT_FRAMEWORK_REVIEW.md). OpenSpec i plan wymagają jednej jawnej akceptacji zakresu i planu, zgodnie z ../../.agents/workflows/implement.md.

## Praca równoległa
Po kontraktach P5 frontend może być implementowany na mockach zgodnych ze schema, a backend i observability niezależnie; odbiór wyłącznie z rzeczywistym połączeniem. Nie zastępować backendu danymi demo. Agent architekt kontroluje dependency rules; agent backend domain/use case, infra adapter; agent UI klient i akcje; agent QA kontrakty/BDD/E2E; reviewer niezależnie sprawdza. Feedback loop: błąd → test reprodukujący → poprawka → ponowny test i review. Agent nie zmienia zatwierdzonych technologii bez approval.
