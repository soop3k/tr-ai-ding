# Backend MVP-5 — szkic do uzgodnienia

## Odpowiedzialność
Paper i Real, wykonania, monitoring 5 min, wydarzenia i newsy Impact First, historia.

## Dane / proponowane encje (niezatwierdzone migracje)
Portfolio, CashLedgerEntry, Position, Execution, PositionReview, ExitSignal, PositionParameterVersion, ClosedTrade, Alert, ScenarioOutcome.

## REST (kandydaci, prefix /api/v1)
GET /portfolios/:id; POST /portfolios/:id/executions; POST /positions/:id/executions; GET /trades; GET /market/impact; GET /calendar; GET /news.

## Kafka (kandydaci)
position.opened.v1; position.review.requested.v1; position.exit.signaled.v1; position.closed.v1; impact.assessed.v1.

## Pytania przed zamknięciem
- Dokładny zakres wejść/wyjść, właściciel danych i reguły walidacji?
- Schemat tabel, klucze, indeksy, retencja i migracje?
- Kontrakty REST, zdarzenia Kafka, klucz partycji, retry, DLQ i idempotencja?
- Co liczy Python, co interpretuje CrewAI, jak testujemy błędy?
- Kryteria odbioru, trace, koszty, bezpieczeństwo i zależności?

Nie implementować na podstawie tego szkicu bez zatwierdzenia szczegółów etapu.
