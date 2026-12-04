# MVP-0 — Platform Foundation v1.0
Status: warsztat zamknięty 03.12.2026; specyfikacja do implementacji, nie gotowa aplikacja. PoC obowiązkowe; podział 0A/0B i Python-only CrewAI Flow zatwierdzone 04.12.2026. Właściciel zatwierdza zmiany architektury.

## Cel
Jedno polecenie Docker Compose uruchamia szkielet tr[A]d[I]ng na VPS 12 GB RAM. Przeglądarka przez domenę HTTPS i Basic Auth komunikuje się tylko z DRF. Zadanie diagnostyczne przechodzi przez PostgreSQL, Outbox, Kafka, FastStream, CrewAI Flow (Python-only), Inbox, rejestr zadań i REST; trace i logi są widoczne w narzędziach.

## Etapy realizacji

- [MVP-0A — Minimal Vertical Slice](stage-a/README.md): pierwszy działający przyrost, diagnostyka end-to-end z CrewAI Flow bez LLM, minimalny UI i Jaeger.
- [Agent Framework Review](stage-a/AGENT_FRAMEWORK_REVIEW.md): obowiązkowa bramka po odbiorze 0A; analiza natywnych sesji Codexa, poprawki frameworka i jawna zgoda użytkownika.
- [MVP-0B — Complete Foundation](stage-b/README.md): uzupełnienie pozostałych wymagań i pełny odbiór MVP-0.

Wspólne dokumenty opisują docelowy stan po 0B. Etapy nie są osobnymi aplikacjami, a 0A nie jest kodem do wyrzucenia. Szczegóły zakresu i kolejności w dokumentach etapów.

## Czytaj w kolejności
1. [Decyzje](DECISIONS.md), [wymagania](REQUIREMENTS.md), [architektura](ARCHITECTURE.md).
2. [Dane](DATABASE.md), [REST](REST_API.md), [OpenAPI](contracts/openapi.yaml), [Kafka](KAFKA_EVENTS.md), [schemat JSON](contracts/message.schema.json).
3. [Przepływy](WORKFLOWS.md), [konfiguracja](CONFIGURATION.md), [observability](OBSERVABILITY.md), [bezpieczeństwo](SECURITY.md).
4. [AppShell](ui/APP-SHELL/SPEC.md), [diagnostyka](ui/UI-00-system-diagnostics/SPEC.md), [placeholder](ui/UI-14-backtesting-placeholder/SPEC.md).
5. [PoC](POC.md), [testy](TESTING.md), [BDD](tests/features/system.feature), [plan](IMPLEMENTATION_PLAN.md), [odbiór](ACCEPTANCE_CRITERIA.md), [runbook](RUNBOOK.md).

## Granice
Brak danych giełdowych, agentów LLM w CrewAI, LLM, strategii, pgvector i schedulera biznesowego. APScheduler od MVP-3. Brak Redis, Celery, DLQ, GitHub Actions, automatycznego deploymentu i backupu w tym etapie. UI-00 jest dodatkowym technicznym ekranem, nie nowym ekranem inwestycyjnym. UI-16/19 od MVP-1. Wszystkie późniejsze MVP nadal robocze.

## Status ustaleń
DECISIONS.md zawiera zatwierdzone wybory. Szczegóły kontraktów w pozostałych dokumentach są proponowaną konkretyzacją wdrożeniową (P); wymagają testów i przeglądu, nie są dodatkowo zatwierdzonymi decyzjami użytkownika. Niekompatybilność PoC blokuje zależny etap; nie wolno po cichu zastąpić biblioteki ani budować własnego silnika. Konkretne wersje dobieramy w PoC, zapisujemy lockfiles i manifest obrazów. Dokumenty MVP-0 mają pierwszeństwo przed wcześniejszymi szkicami.

## Build and development lifecycle
[Containerized build and test lifecycle](BUILD_AND_TEST.md) — mandatory implementation contract for Dockerfile targets, check runners, Taskfile, cache, test isolation and evidence.
