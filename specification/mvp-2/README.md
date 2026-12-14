# MVP-2 — Platforma analityczna

Status: 50 decyzji produktowych zaakceptowanych 14.12.2026; makiety wymagają odbioru wizualnego. Dokumentacja techniczna doprecyzowuje decyzje jako projekt do OpenSpec. Nie jest to samodzielna zgoda na implementację.

## Cel
Wyszukaj instrument, dodaj do ręcznej watchlisty, otwórz dwa wykresy z PostgreSQL, porównaj wskaźniki i uruchom ręcznie technikę lub AI. Zachować MVP-0 i MVP-1. Odczyty i zwykła technika nie zużywają LLM.

## Dokumentacja
- [DECISIONS](DECISIONS.md) — normatywne 2.01–2.50.
- [BACKEND](BACKEND.md), [DATABASE](DATABASE.md), [CONTRACTS](CONTRACTS.md) — projekt techniczny, bez narzucania nowych usług.
- [DELIVERY_PLAN](DELIVERY_PLAN.md) — 2A–2D, odbiór.
- [UI-01](ui/UI-01-dashboard/SPEC.md), [UI-04](ui/UI-04-watchlist/SPEC.md), [UI-05](ui/UI-05-analysis-terminal/SPEC.md), [UI-08](ui/UI-08-analysis-config/SPEC.md), [UI-17](ui/UI-17-settings/SPEC.md).
- [UI_DESIGN](UI_DESIGN.md) — wspólna rama i tekstowe makiety, referencje do oryginalnego prototypu.

Pierwszeństwo: DECISIONS > specyfikacja etapu > docelowy UX. Oryginalny prototyp zawiera funkcje późniejszych MVP i nie stanowi zgody na ich implementację. Zachować AGENTS.md i istniejące kontrakty; aktualne wymagania jakościowe bez nowych bramek.

## Granice
MVP-3: scheduler, automatyczny import, cykl 5 min, scanner, pluginy sygnałów. MVP-4: strategie, rekomendacje, SL/TP, krytyk AI. MVP-5: portfel, newsy, kalendarz i alerty biznesowe. MVP-6: RAG i pamięć. Brak backtestingu, CFD, zleceń brokerskich, automatycznego importu całego rynku, edycji sekretów oraz fikcyjnych rekomendacji. Limit 20 dotyczy przyszłej automatycznej watchlisty, nie ręcznej.

## DoD
Wszystkie 2A–2D zaakceptowane, pięć nowych ekranów zgodnych z zaakceptowanymi makietami, rzeczywiste dane REST/PostgreSQL, dwa wykresy, technika, ręczne AI, snapshot, trwałe preferencje i brak regresji. Docker Compose i migracje, wymagane testy REST/Kafka gdy dotyczy, logi/trace, testy UI i pomiary wydajności na VPS. Znane ograniczenia MVP-1 nie są automatycznie nowym zakresem. Jeden branch mvp-2, końcowy PR po odbiorze, merge osobno.
