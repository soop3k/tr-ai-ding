# Odbiór 0A

- [ ] A-AC01: minimalny stos startuje z czystego checkoutu; migracje działają, testowe zasoby izolowane.
- [ ] A-AC02: UI tworzy rzeczywisty job przez REST, otrzymuje 202 + ID, polling pokazuje COMPLETED i prawidłowy SHA-256.
- [ ] A-AC03: atomic job/outbox, publikacja Kafka, Inbox dedup, ack po commit; rollback i redelivery nie powodują podwójnego efektu.
- [ ] A-AC04: wszystkie zadania aplikacyjne przechodzą przez rzeczywisty CrewAI Flow; Python-only, zero LLM, brak wymagania klucza modelu; wynik i dowód kroku powiązane z próbą.
- [ ] A-AC05: podstawowy timeout/retry i terminalny błąd; brak stale writes lub niekontrolowanego ponownego wykonania.
- [ ] A-AC06: trace REST→outbox→Kafka→worker→Flow dostępny w Jaeger, korelacja z jobem.
- [ ] A-AC07: rzeczywiste unit/integration/BDD/E2E dla zaimplementowanego zakresu; testy atomicity i dedup (T03–T07), odpowiednie części T01/T02/T08/T10/T11/T14–T17/T21/T24, bezpieczne granice i konfiguracja; brak nieuzasadnionych NOT_RUN dla zakresu. Progi i strict checks z ../TESTING.md obowiązują.
- [ ] A-AC08: odpowiednie części POC01–04 PASS, raport z wersjami, poleceniami i dowodami.
- [ ] A-AC09: zaakceptowane zmiany i zintegrowany przyrost, raport ograniczeń i pozostałego zakresu 0B.

- [ ] A-AC10: wersjonowany proces build/test wg [BUILD_AND_TEST.md](../BUILD_AND_TEST.md), rzeczywisty build obrazów runtime/check dla zaimplementowanego zakresu, izolowane runnerzy i udokumentowane polecenia Taskfile; brak obowiązkowych kroków wykonywanych wyłącznie ręcznie poza repo.

Odbiór 0A nie oznacza odbioru całego MVP-0. Następnie obowiązkowy [Agent Framework Review](AGENT_FRAMEWORK_REVIEW.md); dopiero po jego akceptacji można rozpocząć 0B.
