# Backend MVP-1 — szkic do uzgodnienia

## Odpowiedzialność
Adapter jednego dostawcy danych, router LLM, CrewAI smoke workflow, ręczny import i analiza integracyjna.

## Dane / proponowane encje (niezatwierdzone migracje)
Instrument, DataSource, Candle, ImportRun, AnalysisRun, AgentExecution, LLMUsage, OutboxEvent, ProcessedEvent.

## REST (kandydaci, prefix /api/v1)
GET /instruments; POST /imports; POST /analysis/runs; GET /jobs/:id; GET /sources.

## Kafka (kandydaci)
market.import.requested.v1; market.import.completed.v1; analysis.requested.v1; analysis.completed.v1.

## Pytania przed zamknięciem
- Dokładny zakres wejść/wyjść, właściciel danych i reguły walidacji?
- Schemat tabel, klucze, indeksy, retencja i migracje?
- Kontrakty REST, zdarzenia Kafka, klucz partycji, retry, DLQ i idempotencja?
- Co liczy Python, co interpretuje CrewAI, jak testujemy błędy?
- Kryteria odbioru, trace, koszty, bezpieczeństwo i zależności?

Nie implementować na podstawie tego szkicu bez zatwierdzenia szczegółów etapu.
