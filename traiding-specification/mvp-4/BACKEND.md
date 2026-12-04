# Backend MVP-4 — szkic do uzgodnienia

## Odpowiedzialność
Strategie, kontekst rynkowy, CrewAI synteza i krytyka, walidacja Python, rekomendacje wersjonowane, Shadow od pierwszego kwalifikującego się sygnału.

## Dane / proponowane encje (niezatwierdzone migracje)
Strategy, StrategyVersion, Recommendation, RecommendationVersion, Evidence, RiskValidation, MarketEvent, MarketNews, ImpactAssessment, ShadowScenario.

## REST (kandydaci, prefix /api/v1)
GET /recommendations; GET /recommendations/:id; POST /recommendations/:id/reanalyze; POST /recommendations/compare.

## Kafka (kandydaci)
recommendation.requested.v1; recommendation.created.v1; recommendation.invalidated.v1; shadow.scenario.created.v1.

## Pytania przed zamknięciem
- Dokładny zakres wejść/wyjść, właściciel danych i reguły walidacji?
- Schemat tabel, klucze, indeksy, retencja i migracje?
- Kontrakty REST, zdarzenia Kafka, klucz partycji, retry, DLQ i idempotencja?
- Co liczy Python, co interpretuje CrewAI, jak testujemy błędy?
- Kryteria odbioru, trace, koszty, bezpieczeństwo i zależności?

Nie implementować na podstawie tego szkicu bez zatwierdzenia szczegółów etapu.
