# Backend MVP-1 — szkic do uzgodnienia

## Odpowiedzialność
Adapter jednego dostawcy danych, router LLM, CrewAI Flow smoke workflow (Python-only oraz mieszany Python/AI), ręczny import i analiza integracyjna.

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

## Zatwierdzony kierunek orkiestracji
Wszystkie zadania aplikacyjne realizujemy przez CrewAI Flows, także techniczne, jednoetapowe i bez LLM. Python services pozostają niezależne, CrewAI Crews tylko dla zadań AI. Job Registry i PostgreSQL są źródłem prawdy o wykonaniu. Wspólne monitorowanie kroków Python/AI; model danych i API do uzgodnienia (np. FlowRun i StepExecution zamiast traktowania każdego kroku jako AgentExecution). PoC: integracja FastStream, timeout/cancellation, retry, recovery, idempotencja, korelacja trace, brak LLM w Python-only flow i deterministyczna walidacja wyników AI. Szczegóły: [ARCHITECTURE.md](../ARCHITECTURE.md).
