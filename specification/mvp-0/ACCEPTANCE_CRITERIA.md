# Definition of Done
Wszystkie punkty są wymaganiami pełnego odbioru po 0B, nie deklaracją wykonania. Osobny [odbiór 0A](stage-a/ACCEPTANCE_CRITERIA.md) nie zastępuje żadnego z poniższych wymagań. Przed rozpoczęciem 0B obowiązuje [Agent Framework Review](stage-a/AGENT_FRAMEWORK_REVIEW.md).
- [ ] AC01: czysty checkout, `.env` i certyfikaty zgodnie z runbook; `docker compose up -d --build` uruchamia stos; brak ręcznej instalacji runtime.
- [ ] AC02: migracje przy starcie backendu; błąd blokuje readiness i workery; restart zachowuje dane.
- [ ] AC03: pomiar zasobów na VPS 12 GB, brak OOM i niekontrolowanego wzrostu storage; wersje i lockfiles zapisane.
- [ ] AC04: z innego urządzenia domena HTTPS/Basic Auth; subdomeny zabezpieczone; porty wewnętrzne niedostępne publicznie; CSRF test PASS.
- [ ] AC05: AppShell i UI-00 wg spec, disabled przyszłe funkcje, Backtesting placeholder.
- [ ] AC06: REST, Problem Details, OpenAPI/Swagger, generowany klient TS; bez WS/SSE.
- [ ] AC07: UI test, status, historia, retry, trace, health i links działają na realnym backendzie; loading/stale/error.
- [ ] AC08: POC01 PASS; job + Outbox atomic i publikacja do Kafka.
- [ ] AC09: POC02 PASS; inbox, duplicate, offset, concurrency, restart.
- [ ] AC10: proste retry, terminalny FAILED, brak DLQ, invalid message log.
- [ ] AC11: lease heartbeat, INTERRUPTED, ręczne retry, fencing, historia wszystkich prób.
- [ ] AC12: POC03 PASS; Jaeger, Loki, Prometheus, Grafana, Kafbat dostępne; korelacja i bezpieczne logi.
- [ ] AC13: 7 dni telemetry, 30 dni terminalnych technicznych jobów, bez usuwania pending i bez utraty dedup przed replay horizon.
- [ ] AC14: granice Clean Architecture, Unit of Work, DI, config validated; arch tests PASS.
- [ ] AC15: testy lokalne T01–T23, BDD, coverage 90/80, strict checks, udokumentowane uruchomienie.
- [ ] AC16: użytkownik otrzymał raport PoC, testów, ograniczeń i zaakceptował ewentualne zmiany architektury. Nie przechodzić do MVP-1 przed odbiorem.

- [ ] AC17: POC04 PASS; wszystkie zadania aplikacyjne MVP-0 wykonują się przez CrewAI Flow bez LLM; wspólny trwały monitoring kroków i prób, retry/recovery z fencingiem; brak obejścia Flow przez handler.
- [ ] AC18: odbiór 0A i udokumentowana akceptacja Agent Framework Review przed rozpoczęciem 0B.

- [ ] AC19: pełny wersjonowany proces [BUILD_AND_TEST.md](BUILD_AND_TEST.md), multi-stage runtime/check images, izolowane testy, lockfiles, cache i rzeczywisty task check PASS na odebranej rewizji.
