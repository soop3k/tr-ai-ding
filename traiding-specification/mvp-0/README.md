# MVP-0 — Platform Foundation v1.0
Status: warsztat zamknięty 03.12.2026; specyfikacja do implementacji, nie gotowa aplikacja. PoC obowiązkowe. Właściciel zatwierdza zmiany architektury.

## Cel
Jedno polecenie Docker Compose uruchamia szkielet tr[A]d[I]ng na VPS 12 GB RAM. Przeglądarka przez domenę HTTPS i Basic Auth komunikuje się tylko z DRF. Zadanie diagnostyczne przechodzi przez PostgreSQL, Outbox, Kafka, FastStream, Inbox, rejestr zadań i REST; trace i logi są widoczne w narzędziach.

## Czytaj w kolejności
1. [Decyzje](DECISIONS.md), [wymagania](REQUIREMENTS.md), [architektura](ARCHITECTURE.md).
2. [Dane](DATABASE.md), [REST](REST_API.md), [OpenAPI](contracts/openapi.yaml), [Kafka](KAFKA_EVENTS.md), [schemat JSON](contracts/message.schema.json).
3. [Przepływy](WORKFLOWS.md), [konfiguracja](CONFIGURATION.md), [observability](OBSERVABILITY.md), [bezpieczeństwo](SECURITY.md).
4. [AppShell](ui/APP-SHELL/SPEC.md), [diagnostyka](ui/UI-00-system-diagnostics/SPEC.md), [placeholder](ui/UI-14-backtesting-placeholder/SPEC.md).
5. [PoC](POC.md), [testy](TESTING.md), [BDD](tests/features/system.feature), [plan](IMPLEMENTATION_PLAN.md), [odbiór](ACCEPTANCE_CRITERIA.md), [runbook](RUNBOOK.md).

## Granice
Brak danych giełdowych, CrewAI, LLM, strategii, pgvector i schedulera biznesowego. APScheduler od MVP-3. Brak Redis, Celery, DLQ, GitHub Actions, automatycznego deploymentu i backupu w tym etapie. UI-00 jest dodatkowym technicznym ekranem, nie nowym ekranem inwestycyjnym. UI-16/19 od MVP-1. Wszystkie późniejsze MVP nadal robocze.

## Status ustaleń
DECISIONS.md zawiera zatwierdzone wybory. Szczegóły kontraktów w pozostałych dokumentach są proponowaną konkretyzacją wdrożeniową (P); wymagają testów i przeglądu, nie są dodatkowo zatwierdzonymi decyzjami użytkownika. Niekompatybilność PoC blokuje zależny etap; nie wolno po cichu zastąpić biblioteki ani budować własnego silnika. Konkretne wersje dobieramy w PoC, zapisujemy lockfiles i manifest obrazów. Dokumenty MVP-0 mają pierwszeństwo przed wcześniejszymi szkicami.
