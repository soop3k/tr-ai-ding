# MVP-1 — Integracje i pierwsza analiza instrumentu

**Status: decyzje produktowe zatwierdzone 2026-12-07; szczegółowy projekt przygotowany do uzgodnienia w OpenSpec i planie po weryfikacji MVP-0.** Nie jest to zgoda na rozpoczęcie kodowania.

Proces realizacji: [OMX + OpenSpec](../../.agents/skills/openspec-omx/SKILL.md). Jedna akceptacja zakresu i planu per przyrost, odbiór funkcjonalności i końcowy odbiór MVP; bez własnych trybów, Quality Gates i bramek zadań. Team opcjonalny; aktualne reguły w AGENTS.md.

## Cel
Użytkownik wyszukuje pojedynczy instrument, uruchamia ręczny import lub analizę, rzeczywiste notowania trafiają do PostgreSQL, Python liczy wskaźniki, CrewAI koordynuje wykonanie i trzech agentów AI tworzy zwalidowane podsumowanie, a UI-16 pokazuje kroki, koszty i wynik. UI-19 pokazuje dostępność skonfigurowanych dostawców i pozwala testować konkretne capability.

## Dokumentacja
- [DECISIONS.md](DECISIONS.md) — 50 decyzji warsztatu (normatywne).
- [BACKEND.md](BACKEND.md) — wymagania domenowe, architektura, orkiestracja i niezawodność.
- [DATABASE.md](DATABASE.md) — projekt logiczny danych i retencji.
- [CONTRACTS.md](CONTRACTS.md) — projekt REST, Kafka, konfiguracji i wyników.
- [DELIVERY_PLAN.md](DELIVERY_PLAN.md) — pięć przyrostów, scenariusze i bramki.
- [UI-16](ui/UI-16-agent-monitor/SPEC.md) i [UI-19](ui/UI-19-data-sources/SPEC.md).

Decyzje warsztatu mają pierwszeństwo przed wcześniejszym szkicem MVP-1 oraz docelowymi funkcjami UI w zakresie etapu. Szczegóły projektowe nieuzgodnione wprost są propozycją do zatwierdzenia w OpenSpec; zachować istniejące kompatybilne kontrakty MVP-0. Nie narzucać nazw klas, dodatkowej infrastruktury ani osobnych procesów poza zatwierdzonymi.

## Definition of Done
Wszystkie A–E wdrożone i zaakceptowane produktowo po kolei; rzeczywiste źródła Alpaca Markets dla US stocks/ETFs oraz opcjonalne Twelve Data (w zweryfikowanym zakresie), notowania z provenance i jawne ograniczenia; realne wywołanie LLM przez LiteLLM/CrewAI, deterministyczna walidacja; niezmienne snapshoty; trwały Job Registry z krokami, retry/recovery, cancellation i monitoringiem. Budżety, konkurencja, DLQ oraz bezpieczna konfiguracja działają. REST/Kafka i UI przetestowane z rzeczywistymi komponentami, mocki nie zastępują odbioru realnej integracji. Docker Compose i migracje działają, logi/trace dostępne; na VPS autoryzowany odbiór każdego przyrostu. Obowiązuje odbiór funkcjonalności i końcowy odbiór MVP wg AGENTS.md oraz istniejące reguły bezpieczeństwa.

## Granice
MVP-2: terminal z wykresami, dashboard, watchlista, pełny katalog instrumentów (do dalszego warsztatu). MVP-3: scheduler, automatyczny import rynkowy, cykl 5 min, skaner, pluginy sygnałów. MVP-4: strategie, rekomendacje kupna/sprzedaży, SL/TP, krytyk AI. Nie implementować newsów/makro, RAG, portfela, CFD, backtestingu, automatycznych zleceń, konfiguracji źródeł z UI, szablonów analiz, własnego silnika workflow, SSE/WS, mikroserwisów, osobnego storage lub LLM proxy.


## Amendment — provider architecture (approved 2026-12-09)

Alpaca Markets is the primary provider for US stocks and ETFs through the Market Data API only; brokerage and order execution are excluded. Twelve Data is optional and configurable for uncovered markets/data types; a paid subscription is not required. Provider selection is capability-based, not a global primary/fallback flag. Feed, adjustment policy, freshness, quota and provenance are part of the selected route. See the approved OpenSpec change `mvp-1-provider-architecture` before implementation.
