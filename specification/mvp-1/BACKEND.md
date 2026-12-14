# MVP-1 — backend

Wymagania wynikają z [DECISIONS.md](DECISIONS.md). Kontrakty projektowe w [CONTRACTS.md](CONTRACTS.md), model logiczny w [DATABASE.md](DATABASE.md). Przed kodowaniem uzgodnić faktyczne repo MVP-0, bez przepisywania działającego kodu; zachować modularny monolit Django, porty/adapters, ręczne DI, Unit of Work, istniejące Job Registry, Outbox/Inbox, trace i security. Nie implementować poza zatwierdzonym zakresem OpenSpec i planu.

## Moduły
| Moduł | Własność | Publiczne operacje |
|---|---|---|
| market_data | instrumenty, mapowania, świece, ceny, fundamenty, importy, capability i status dostawców | search/register, get capabilities, import range, read data, test source |
| technical_analysis | deterministyczne wskaźniki i wyniki | calculate from immutable input, available indicators |
| llm | routing, limity, wywołania, koszt, tokeny | resolve route, reserve budget, invoke, settle usage |
| workflows | natywne CrewAI Flows, kroki, kompozycja | dispatch typed job, recovery, cancellation |
| analysis | wyniki, snapshoty, wersje konfiguracji | create/read run, store input and validated output |
| jobs | rozszerzenie istniejącej infrastruktury, nie drugi registry | lifecycle, attempts, steps, result refs, retry/cancel, polling |

Publiczne porty synchroniczne dla wewnętrznego wywołania usług, Kafka/Outbox dla całych asynchronicznych zadań i zdarzeń. Brak cross-domain ORM i transakcji DB przez zewnętrzne I/O. Dwa nowe logiczne workery market data i analysis jako osobne kontenery współdzielące obraz; zachować wymagane procesy systemowe MVP-0. Jedna baza.

## Market data — capability-based providers (1.02-A–1.10, 1.50-A)

`MarketDataProvider` is a typed port for discovery, capabilities, historical candles, latest quotes, snapshots, fundamentals, calendar and source testing. Adapters keep provider SDKs, batching, pagination, rate limiting and response normalization private. `UNKNOWN` capability is never treated as supported.

Providers have explicit roles:

- **Alpaca Markets:** primary for US STOCK/ETF data through the Market Data API only. Use `alpaca-py` stock historical clients and request models for bars, quotes, snapshots and pagination. Free Basic development uses the explicitly labelled IEX feed; SIP is optional and entitlement-gated. No brokerage/order APIs.
- **Twelve Data:** optional/configurable for markets/data types not adequately covered elsewhere. The application must operate without a paid subscription; plan/endpoint limits are capabilities.

A normalized `DataRequest` includes canonical instrument, exchange/MIC, data type, interval, date range, freshness/delay, feed, adjustment, currency and cost policy. A capability record includes provider symbol mapping, market, supported intervals, historical coverage, freshness, feed, adjustment modes, batch/pagination, entitlement, quota and last verification. The resolver filters hard requirements, applies configured market/data-type priorities, scores capability coverage/health/quota/request cost/batch efficiency, and records the selected route.

Fallback is allowed only for compatible semantics and transient/unavailable/unsupported conditions. Never mix IEX and SIP, adjusted and raw series, currencies, timezones or calendars silently. Persist separate series or return `DATA_INCOMPATIBLE`; preserve existing data and snapshots.

Required intervals remain 5m, 15m, 1h and 1D within verified provider capability. REST batch acquisition is the initial approach. Group compatible symbols, deduplicate equivalent requests, query existing coverage first, fetch only missing/open ranges, paginate with checkpoints, and use provider-aware rate/concurrency budgets. Position, watchlist, screening, history, fundamentals and news have separate configurable frequencies. Local aggregation of higher intervals is allowed only from complete compatible lower bars with a recorded aggregation version. WebSocket is an optional future optimization, not an MVP-1 dependency.

Market calendars/session boundaries come from a verified provider calendar or remain unknown; never synthesize weekend/session candles. Validate OHLCV, timestamps, currency, adjustment and quality before idempotent upsert. Store provenance for provider, provider symbol, feed, adjustment, freshness/delay, request range, capability evidence, fetch time, adapter/normalization version and quality.

## Technika (1.18)
Komponenty z publicznym portem calculate(input, validated params)->structured result. Nie buduj plugin framework dla hipotetycznych potrzeb: proste registry/reusable implementations, deterministyczne wywołanie bez LLM. Proponowane defaulty do uzgodnienia w OpenSpec: SMA20/50, EMA20/50, RSI14 Wilder, MACD12/26/9, ATR14 Wilder, volume mean20 i relative volume, wsparcie/opór z lokalnych ekstremów w configurable lookback 50 zamkniętych świec. Ustalić jednoznaczne smoothing/seed, pivot window, tie handling i testy referencyjne. Dane uporządkowane, zamknięte świece domyślnie, żadnego look-ahead; insufficient data jawnie, nie zero ani NaN w JSON. Zachować parametry, wersję algorytmu, wartości, jednostki, timestamp i input refs. Brak strategii, sygnałów wejścia/wyjścia lub backtestingu.

## LLM / AI (1.11–1.16, 1.19–1.22, 1.29)
LiteLLM jako biblioteka, cienki port aplikacyjny i jedna ścieżka rozliczania również dla wywołań CrewAI; nie dopuścić do nieinstrumentowanych calls poza routerem. Zweryfikować rzeczywistą integrację CrewAI z routerem i możliwość obserwacji wszystkich prób (PoC w D). Sekrety .env, YAML deklaruje role i tasks oraz routing: per-run override dozwolonego modelu/parametrów > agent+task > agent/task zgodnie z jednoznaczną precedence uzgodnioną w OpenSpec > global. Fallback po kwalifikowalnym błędzie, nie po anulowaniu lub przekroczeniu budżetu; każda faktyczna próba odnotowana. Nie zmieniaj globalnych defaultów przez run. Nie wprowadzaj płatnego dostawcy/modelu bez konfiguracji i autoryzacji.

Globalny budżet dzienny/miesięczny (USD, proponowana granica UTC); atomowa rezerwacja kosztu szacunkowego przed dispatch, settlement wg usage, release tylko gdy wiadomo że koszt nie powstał; unknown charge jawny i konserwatywny. Nie obiecuj absolutnej zgodności z rachunkiem dostawcy; konkurencja nie może omijać limitu. Brak skonfigurowanej wyceny lub niepewny stan budżetu blokuje nowe płatne wywołanie do bezpiecznego rozstrzygnięcia. Python-only nadal działa. Limity/config versions w snapshotach bez kluczy API. Sanitized prompt/in/out, wynik i tokeny/cost/time w trwałym zapisie; nie zapisuj ukrytego rozumowania, sekretów, auth headers ani całej konfiguracji środowiska.

CrewAI role: technical (interpretuje wyliczone dowody), fundamental (interpretuje dostępne fundamenty, missing/N/A jawne), synthesis (wymaga ukończenia obu wybranych upstream w pełnym domyślnym flow). Równoległe niezależne kroki, synteza po zależnościach. Per-run wybór agentów tylko z dozwolonej konfiguracji, waliduj graf; jeśli wyłączono agenta jawnie przed uruchomieniem, wynik opisz jako ograniczony zamówiony zakres, nie pełna analiza. Awaria wymaganego kroku nie pozwala na częściową syntezę. Python waliduje struktury Pydantic, referencje do rzeczywistych inputów, brak niedozwolonych sygnałów transakcyjnych; błędny JSON jest błędem kroku, bounded retry. AI nie wylicza wskaźników ani nie wymyśla danych.

## Pięć natywnych Flows (1.17)
1. SOURCE_TEST: sprawdzenie dostawcy -> zapis statusu i wyniku.
2. MARKET_IMPORT: resolve instrument/capability -> fetch/validate/normalize -> persist -> import summary.
3. TECHNICAL_ANALYSIS: check existing closed candles -> acquire missing data through the market-data worker path -> freeze input -> calculate -> validate/persist. Brak wystarczających danych = jawny błąd lub status ograniczenia, bez fikcyjnych wyników.
4. AI_ANALYSIS: freeze wskazane istniejące dane i wyniki techniczne -> technical/fundamental agents (parallel where valid) -> synthesis -> validation/persist.
5. FULL_ANALYSIS: resolve instrument -> import missing data (w tym dostępne fundamenty/quote) -> immutable snapshot -> calculate -> AI steps -> validate/persist. Współdziel Python services, nie uruchamiaj drugiego konkurencyjnego job registry ani nie publikuj Kafka dla każdego kroku. Wewnętrzne operacje importu muszą respektować ten sam globalny limit co Market Data Worker; jeśli dwa procesy, limit współdzielony lub zweryfikowany partycjonowany budżet, nie dwa niezależne semafory z podwojonym limitem.

Wszystkie asynchroniczne application jobs workerów wchodzą przez natywny Flow, również Python-only i single-step. Infrastructure probes, leases, inbox/outbox, trigger/recovery primitives nie są odrębnymi business flows. Flows w Pythonie, Crews tylko AI, business code framework-independent. Trwały Job Registry + PostgreSQL jedyne źródło prawdy; nie polegać na pamięci procesu ani drugim autorytatywnym CrewAI store. Sprawdź wspierane mechanizmy CrewAI, nie zakładaj natywnego trwałego resume/cancel; zrealizuj minimalny adapter/checkpoint w ramach istniejącego registry, bez własnego silnika DAG.

## Lifecycle, retries, recovery, limits
Rozszerzyć istniejące statusy o CANCEL_REQUESTED/CANCELLED (propozycja; reconcile actual MVP-0). Każdy logiczny step ma stabilny ID, dependencies, attempt, type PYTHON/AI, timestamps, state, refs, sanitized error i trace; próby append-only. Checkpoint ukończonego kroku i efekt DB atomowo w granicach właściciela, idempotentne effect keys i fencing przy aktualizacji. Nie otwierać transakcji na czas network/LLM. Retry zachowuje skuteczne kroki i immutable input/config snapshot, ponawia błędne i dotknięte zależne, bez ponownego kosztu ukończonych calls. Jeśli proces padł między zewnętrznym call a checkpoint, możliwe powtórzenie i koszt; jawna historia unknown outcomes. Retry na transient, nie permanent validation; ręczny retry z nową generation zgodnie z MVP-0. Recovery lease-expiry po restartach, bez równoległego wykonania starego właściciela; no infinite retries. Cancel blokuje nowe kroki/retry, fencing broni przed późnym wynikiem, in-flight call może dobiec końca i koszt się liczy; nie obiecuj przerwania dostawcy. Nie kasuj historii.

Idempotency-Key HTTP jak MVP-0 oraz dedup identycznego aktywnego business job (canonical fingerprint job type/instrument/inputs/effective config; atomic unique active). Różne parametry mogą działać równolegle. Po terminalnym wyniku nowa intencja dopuszcza nowy job; stary HTTP key zawsze ten sam wynik. Osobne konfigurowalne limity import/CPU/LLM/provider, zweryfikować globalne egzekwowanie ponad workerami; slot cleanup po crash i nieblokujące I/O. Bounded timeout i retry config; użyj natywnych mechanizmów gdzie możliwe, nie twórz nowej kolejki. Kafka at-least-once, DLQ wyłącznie błędów komunikatu, job business failures do registry. Monitoruj realne step state, trace, attempts, error i budget. Więcej w CONTRACTS.md.

## PoC jako część działającego przyrostu
A: FastStream→Flow→Python-only→PostgreSQL→UI; zero LLM i rzeczywiste dane; timeout/cancel/idempotency/recovery baseline. D: CrewAI/LLM router, poprawne structured output, koszt, fallback i równoległe agent steps. E: awaria workera/lease, duplicate/redelivery, budget/concurrency i odtwarzanie kroków po restarcie. Nie dodawać osobnych scaffold-only pakietów; mandatory PoC failure = zgłoszenie z dowodem, bez samowolnej zamiany technologii. Dokładne wartości techniczne/progi niezatwierdzone w warsztacie ustalić w uzgodnieniu OpenSpec i planu na podstawie realnej implementacji.
