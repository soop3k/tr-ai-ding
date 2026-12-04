# Backend MVP-6 — szkic do uzgodnienia

## Odpowiedzialność
pgvector, embeddingi snapshotów, wyszukiwanie i porównanie, Post-Trade, wyniki strategii, pełna ewaluacja Shadow.

## Dane / proponowane encje (niezatwierdzone migracje)
SemanticDocument, HistoricalCase, CaseOutcome, RetrievalRun, PostTradeReport, StrategyPerformanceSnapshot.

## REST (kandydaci, prefix /api/v1)
POST /memory/search; GET /memory/cases/:id; GET /recommendations/:id/similar-cases; GET /strategies/performance; GET /trades/:id/report.

## Kafka (kandydaci)
scenario.evaluated.v1; posttrade.requested.v1; posttrade.completed.v1; memory.index.requested.v1; memory.indexed.v1.

## Pytania przed zamknięciem
- Dokładny zakres wejść/wyjść, właściciel danych i reguły walidacji?
- Schemat tabel, klucze, indeksy, retencja i migracje?
- Kontrakty REST, zdarzenia Kafka, klucz partycji, retry, DLQ i idempotencja?
- Co liczy Python, co interpretuje CrewAI, jak testujemy błędy?
- Kryteria odbioru, trace, koszty, bezpieczeństwo i zależności?

Nie implementować na podstawie tego szkicu bez zatwierdzenia szczegółów etapu.
