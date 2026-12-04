# UI-00 — Stan systemu
Route `/system`. Dodatkowy ekran techniczny, nie zmienia numeracji 19 ekranów inwestycyjnych. UI-16 monitoring agentów rozszerza go w MVP-1, bez duplikacji job registry.

## Layout
Nagłówek „Stan systemu”, wersja, odśwież. 6 kart REST API/PostgreSQL/Kafka/Worker/Outbox/Telemetria z status + timestamp + detail; dodatkowy status maintenance w szczegółach. Panel testu E2E (REST→DB→Outbox→Kafka→worker→DB→REST), akcje testu, wynik/checksum. Panel historii: paginowana tabela ID/type/status/progress/attempts/created_at/updated_at; filtr status. Drawer szczegółów: job ID, generation, current step, result lub error, timestamps, lista wszystkich prób, trace per próba. Linki Grafana/Jaeger/Kafbat/Swagger. Dark Navy, bez ozdobników, statusy z ikoną i tekstem. Na małym ekranie karty 2 kolumny, tabela scroll, drawer pełna szerokość.

## Akcje i stany
[ACTIONS](ACTIONS.md), [REST](REST_API.md), [STATES](STATES.md), [odbiór](ACCEPTANCE_CRITERIA.md). Wszystkie akcje biznesowe mapują się na kontrakty centralne. Filtry/paginacja standardowo, bez osobnej logiki biznesowej. Brak przycisku cancel/reset DB/delete job. Tryby failure są jawnie symulowane tylko na diagnostyce; nie wyłączają brokera/workera. Realne awarie testowane przez test runner, nie UI.
