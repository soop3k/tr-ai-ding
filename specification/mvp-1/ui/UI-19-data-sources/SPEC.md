# UI-19 — Źródła danych (MVP-1)

/settings/sources; dark/PL/compact/fixed zgodnie z [UI_COMMON.md](../../../UI_COMMON.md). Decyzja 1.43 A: minimalna lista źródeł, status dostępności i test połączenia. Konfiguracja wyłącznie .env (1.10). Nie implementować konfiguratora, edycji kluczy, włączania/wyłączania, dashboardu statystyk providerów ani ręcznego importu w UI-19. Import jest w UI-16.

## Układ i akcje
Tabela Alpaca Markets, Twelve Data i Twelve Data (tylko włączone/skonfigurowane): nazwa, status UP/DOWN/DEGRADED/UNKNOWN/NOT_CONFIGURED (finalny enum do uzgodnienia w OpenSpec), czas ostatniego sprawdzenia, sanitized krótki komunikat, przycisk „Testuj połączenie”. Brak testu = UNKNOWN, nie UP. Stary wynik oznaczony stale. Status rzeczywistej integracji nie gwarantuje pokrycia wszystkich instrumentów/interwałów. Brak klucza lub wyłączone źródło jawny; nie ujawniaj sekretu ani jego fragmentu. Brak edycji. Możliwość przejścia do job detail UI-16 po uruchomieniu testu.

| Akcja | Kontrakt |
|---|---|
| Odczyt | GET /api/v1/sources |
| Test | POST /api/v1/sources/{id}/test, Idempotency-Key, 202 + job_id |
| Śledzenie | GET /api/v1/system/jobs/{id}, link do /agents z kontekstem job |

Test jest natywnym Python-only CrewAI Flow, nie wywołuje LLM. Oczekuj terminalnego statusu, następnie odśwież źródło. Pending/disabled, retry sieciowy z tym samym key, error/timeout/rate limit jawne. Nie przedstawiaj sukcesu przed realnym wynikiem. Nie obiecuj real-time danych na podstawie samego testu. Loading/empty/stale/offline/unauthorized, obsługa klawiaturą.

## Przyrosty i odbiór
1A Alpaca capability test for US stocks/ETFs with explicit feed; 1B adds optional Twelve Data with documented capabilities. Testy happy path, unavailable, missing config, timeout i retry UI; rzeczywisty test obu źródeł w ich dostępnym zakresie. Brak zakupu planu lub dodawania kolejnego dostawcy bez zgody. Ręczny import i pełne statystyki aplikacyjne w UI-16. Docelowe rozszerzenia źródeł poza MVP-1 wymagają oddzielnych decyzji.


Status rows expose provider role, market/feed scope, capability summary, latency, quota remaining/reset where available, freshness and fallback activity. They never expose credentials. A source test proves only the tested provider/instrument/feed capability.
