# Backend MVP-2 — szkic do uzgodnienia

## Odpowiedzialność
Pulpit, terminal z wykresami, ręczna watchlista, konfiguracja analizy, podstawowe ustawienia.

## Dane / proponowane encje (niezatwierdzone migracje)
WatchlistEntry, AnalysisConfiguration, AppSetting; rozbudowa Candle i AnalysisRun.

## REST (kandydaci, prefix /api/v1)
GET /dashboard; GET /instruments/:id/candles; GET/POST /watchlist; PATCH/DELETE /watchlist/:id; POST /analysis/runs.

## Kafka (kandydaci)
watchlist.changed.v1; analysis.requested.v1.

## Pytania przed zamknięciem
- Dokładny zakres wejść/wyjść, właściciel danych i reguły walidacji?
- Schemat tabel, klucze, indeksy, retencja i migracje?
- Kontrakty REST, zdarzenia Kafka, klucz partycji, retry, DLQ i idempotencja?
- Co liczy Python, co interpretuje CrewAI, jak testujemy błędy?
- Kryteria odbioru, trace, koszty, bezpieczeństwo i zależności?

Nie implementować na podstawie tego szkicu bez zatwierdzenia szczegółów etapu.
