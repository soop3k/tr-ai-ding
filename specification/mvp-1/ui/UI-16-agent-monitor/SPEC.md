# UI-16 — Monitoring agentów (MVP-1)

/agents; dark/PL/compact/fixed zgodnie z [UI_COMMON.md](../../../UI_COMMON.md). Zakres MVP-1 wg decyzji 1.26–1.29, 1.40–1.42; zastępuje wcześniejszy szkic tego ekranu. Nie implementować UI-17/18/19 tutaj. Brak automatycznych cykli, rekomendacji, pozycji, RAG i post-trade w tym etapie.

## Układ
1. Strona startowa otwiera „Monitoring zadań”. Akcje „Nowe zadanie” i „Odśwież”. KPI: aktywne, zakończone, błędy, ponowienia, koszt dziś, budżet dzienny/miesięczny (spent/reserved/unknown/limit, waluta USD). Brak danych nie jest zerem. Status aktywności z Job Registry, nie mock.
2. Domyślna kolejka pokazuje aktywne zadania wszystkich typów: instrument, bieżące kroki (może być kilka), model gdy AI, czas, status, progress oparty o rzeczywiste kroki. Widok wszystkich zadań i historia filtrowane wg statusu, typu, instrumentu, okresu, agenta/modelu gdzie dostępne; sort created_at DESC, pagination. Wyszukaj, zachowaj selekcję przy pollingu.
3. Szczegóły procesu: job ID, typ, input/effective config snapshot, generation, timestamps, status, wynik/ref, błąd, trace, akcje Ponów/Anuluj. Graf dependency DAG pokazuje Python/AI i status/attempt/duration każdego kroku; dostępna alternatywa tabeli i klawiatura. Nie przedstawiaj przewidywanego kroku jako wykonanego. Po kliknięciu krok: sanitized wejścia/wyjścia lub referencje, historia prób, błąd, timing, trace Jaeger (allowlisted URL), AI-only model, tokeny, koszt, prompt/response, expired indicator. Bez private reasoning. Python pokazuje „nie dotyczy”, nie fikcyjne 0 tokenów.
4. Statystyki okresowe: success/failure/cancel counts, retry counts, średni czas, koszty i tokeny per model/agent, wykresy historyczne, filtry okres/model/agent. Porównanie kosztów/wykonania nie jest oceną trafności inwestycji. Koszt nieznany jawny; zachowaj historyczne agregaty po retencji.
5. „Nowe zadanie” otwiera osobny panel uruchamiania: instrument search by ticker/name/exchange; select exact venue/currency/type, register if new; type Import/Technika/AI/Pełna analiza, supported interval 5m/15m/1h/1D, okres default per interval z override, wskaźniki i parametry, wybór dozwolonych agentów/modeli/parametrów wykonania; dla AI-only wybór istniejącego wyniku technicznego. Source test uruchamia się w UI-19 i jest widoczny tutaj. Formularz zależny od typu; waliduj capabilities, model bounds i zależności agentów. Override tylko dla run, nie zmienia YAML, brak zapisanych szablonów. Wyświetl jawne ograniczenia źródeł i budżetu; brak wymaganej konfiguracji blokuje start AI, nie Python.

## Akcje i kontrakty
Patrz [CONTRACTS.md](../../CONTRACTS.md). Wszystkie mutacje idempotentne, 202 + job_id + polling, zachowaj key przy network retry.
| Akcja | REST /api/v1 |
|---|---|
| Lista i szczegóły | GET /system/jobs, /system/jobs/{id} |
| Graf i próby | GET /system/jobs/{id}/steps, /system/jobs/{id}/steps/{key}/executions, /system/jobs/{id}/executions |
| Wynik i snapshot | GET /analysis/runs/{id}, /analysis/runs/{id}/snapshot; GET /imports/{id} |
| Statystyki i budżet | GET /system/jobs/statistics, /llm/budget, /llm/usage/{id} |
| Wyszukaj/zapisz | GET /instruments/search, POST /instruments |
| Konfiguracja formularza | GET /analysis/configuration |
| Start | POST /imports, /analysis/technical-runs, /analysis/ai-runs, /analysis/runs |
| Ponów | POST /system/jobs/{id}/retry (failed/interrupted, wg lifecycle) |
| Anuluj | POST /system/jobs/{id}/cancel (aktywne, potwierdzenie; in-flight koszt możliwy) |

Polling REST: aktywny widoczny szczegół co 1 s, lista/stats rzadziej (proponowane 10 s dla listy, 30 s dla stats); brak SSE/WS, backoff przy błędzie, dedup/abort requests, hidden tab pauzuje, revalidate po focus; terminalny job stop detail polling. Ręczne odświeżenie. Nie resetuj stanu przy chwilowym błędzie.

Stany: skeleton, empty, brak dopasowań, stale/offline z last successful time, error, disabled pending, brak uprawnień, not configured, invalid form, budget exhausted, cancelled/cancel requested, interrupted, expired technical payload. Nie oferować ponowienia niepoprawnego stanu. Przy duplicate active pokaż istniejący job. Przy braku danych/awarii wymaganego AI kroku nie prezentuj pełnego wyniku. Nie wyświetlaj sekretów nawet w błędach.

## Przyrosty i odbiór
A minimalna lista/graf Python i import, B search/register, C konfiguracja techniki i wynik, D AI i koszt/budżet, E pełne statystyki, overrides i recovery UX. Funkcje późniejszych przyrostów ukryte lub oznaczone jako niedostępne, bez mock success. Każda aktywna akcja ma happy/error/unavailable i Playwright ścieżkę wg [DELIVERY_PLAN.md](../../DELIVERY_PLAN.md). Realne REST i realny flow. Szczegółowe pole/label/layout do dopasowania w uzgodnieniu OpenSpec i planu bez rozszerzania funkcji.
