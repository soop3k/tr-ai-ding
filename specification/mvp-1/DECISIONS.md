# Decyzje MVP-1 — warsztat 2026-12-07

Status: 50 decyzji produktowych zatwierdzonych w warsztacie. Szczegółowe propozycje kontraktów i techniczne wartości domyślne w pozostałych dokumentach wymagają uzgodnienia w istniejącym procesie uzgodnienia OpenSpec i planu. To nie jest zgoda na implementację, merge ani deployment. Numeracja 1.01–1.50 odnosi się do warsztatu i zastępuje wcześniejszą roboczą tabelę 1-01–1-05; wcześniejszy zatwierdzony kierunek CrewAI i monitoringu zachowany.

| ID | Opcja | Zatwierdzona decyzja |
|---|---|---|
| 1.01 | B | Pierwsza działająca analiza instrumentu: rzeczywiste dane, Python, AI, monitoring. |
| 1.02 | C | Alpaca Markets i Twelve Data za wspólną abstrakcją; capability routing. |
| 1.03 | B | OHLCV, aktualna cena z czasem źródła, podstawowe fundamenty, kapitalizacja, sektor, branża. Bez newsów i makro. |
| 1.04 | B | 5m, 15m, 1h, 1D w granicach możliwości źródeł. |
| 1.05 | B | Akcje USA, Europy, Polski, ETF; rozszerzalny model instrumentów. |
| 1.06 | B | Wyszukiwanie przez API i zapis wybranego instrumentu; pełny katalog nie w MVP-1 (korekta wcześniejszego C). |
| 1.07 | C | Trwałe świece, przyrostowe importy, wykrywanie luk z kalendarzem sesji, aktualizacja świec otwartych, kontrola jakości. |
| 1.08 | B | Konfigurowalna historia: 5m 30 dni, 15m 60 dni, 1h 1 rok, 1D 5 lat; ograniczenia źródeł nadrzędne. |
| 1.09 | B | Fallback na awarię, limit, brak instrumentu/interwału, niekompletne dane; provenance i kontrola zgodności metodologii. |
| 1.10 | A | Konfiguracja dostawców danych tylko .env; bez edycji w UI. |
| 1.11 | B | LiteLLM jako biblioteka Python za cienkim portem; bez proxy. |
| 1.12 | B | Globalny model oraz przypisania agent/zadanie, primary/fallback. |
| 1.13 | B | Sekrety LLM w .env; parametry, modele i routing w wersjonowanym YAML. |
| 1.14 | B | Tokeny i koszt per call; globalne limity dzienne/miesięczne; Python działa mimo limitu AI. |
| 1.15 | B | Definicje agentów i zadań AI w YAML; narzędzia i logika w Pythonie. |
| 1.16 | A | Natywne CrewAI Flows definiowane w Pythonie, bez własnego silnika workflow. |
| 1.17 | C | Pięć ręcznych procesów: test źródła, import, technika, AI, kompleksowa analiza pojedynczego instrumentu. |
| 1.18 | B | SMA, EMA, RSI, MACD, ATR, wolumen, wsparcie/opór jako niezależne konfigurowalne komponenty. Bez strategii. |
| 1.19 | B | Analityk techniczny i fundamentalny równolegle; agent syntezy po obu. Bez krytyka w MVP-1. |
| 1.20 | B | Walidowany JSON/Pydantic, opis i referencje do dowodów. |
| 1.21 | C | Pełna historia wyników i konfiguracji oraz niezmienne snapshoty danych wejściowych. |
| 1.22 | B | Ponów tylko nieudane i zależne kroki, zachowaj sukcesy; bez częściowej syntezy po awarii wymaganego agenta. |
| 1.23 | C | Auto-retry błędów tymczasowych, manual retry, recovery po awarii/restartach. |
| 1.24 | B | Anulowanie z zachowaniem historii i kosztów; bez pause/resume na żądanie. |
| 1.25 | C | Oddzielne limity importu, Python, LLM oraz dostawców API. |
| 1.26 | C | Graf kroków Python/AI, wejścia/wyjścia, historia prób, trace Jaeger, koszty, tokeny. |
| 1.27 | B | Adaptacyjny polling REST: aktywny proces co 1 s, pozostałe rzadziej; bez SSE/WS. |
| 1.28 | C | UI-16: KPI, aktywni agenci, historia, filtry, statystyki, wykresy kosztów i czasu/błędów/retry. |
| 1.29 | B | Sanitized instrukcje, dane wejściowe i odpowiedzi LLM, bez sekretów i prywatnego rozumowania. |
| 1.30 | B | Konfigurowalna retencja: świece, analizy/snapshoty, agregaty kosztów bezterminowo; kroki 90 dni; pełne prompty/odpowiedzi 30 dni; infrastruktura 7 dni; zachować niezbędne dowody audytu. |
| 1.31 | B | Modularny monolit: market_data, technical_analysis, llm, workflows, analysis, istniejące jobs. |
| 1.32 | B | PostgreSQL public, prefiksy modułów, własność i publiczne kontrakty. |
| 1.33 | B | Wyniki biznesowe w modułach; Job Registry status, metadane, referencje; mały JSONB techniczny. |
| 1.34 | C | Synchroniczne porty wewnętrzne, Kafka/Outbox dla asynchronicznych komend i zdarzeń. |
| 1.35 | B | Market Data Worker i Analysis Worker, wspólny obraz, osobne kontenery i limity; zachować istniejące wymagane procesy MVP-0. |
| 1.36 | B | Topiki per domena danych, analiz i zdarzeń wykonania; nie per krok. |
| 1.37 | B | DLQ błędów komunikatów Kafka, diagnostyka Kafbat; brak własnego UI DLQ. |
| 1.38 | B | Identyczny aktywny proces deduplikowany; nowy po zakończeniu dozwolony. |
| 1.39 | B | Dedykowane biznesowe REST start; wspólne API monitoringu/retry/cancel. |
| 1.40 | B | UI-16 panel uruchamiania z wyszukiwaniem instrumentu i parametrami. Terminal w MVP-2. |
| 1.41 | C | Per-run historia, wskaźniki i parametry, wybór agentów/modeli/parametrów wykonania; bez modyfikacji globalnego YAML. |
| 1.42 | A | Bez zapisywania szablonów; globalne defaulty + override per run + snapshot. |
| 1.43 | A | UI-19 tylko lista, dostępność, test połączenia; import w UI-16. |
| 1.44 | B | Powtarzalne automatyczne testy z mockami + obowiązkowe rzeczywiste testy integracji do odbioru. |
| 1.45 | C | Pięć vertical slices MVP-1A–1E. |
| 1.46 | B | Akceptacja produktowa każdego przyrostu przed następnym. |
| 1.47 | B | Działająca aplikacja na VPS + manualne scenariusze odbioru; E2E nadal obowiązkowe wg zakresu. |
| 1.48 | B | Szczegółowa specyfikacja i kontrakty; agenci projektują plan implementacyjny, nie zakres produktu. |
| 1.49 | B | Specyfikacja teraz, przed implementacją uzgodnienie z realnym kodem MVP-0; bez przebudowy fundamentów. |
| 1.50 | A | Ograniczyć zakres do rzeczywistych możliwości Alpaca Markets i Twelve Data; brak obowiązku pełnego pokrycia rynków/interwałów/historii. Nie dokupować usług ani dodawać dostawców bez odrębnej decyzji. |

Reguła nadrzędna 1.50: celowane rynki, interwały i okresy są konfiguracją żądaną, a nie gwarancją danych. Weryfikuj capability per dostawca/instrument/plan; ujawniaj braki, nie generuj fikcyjnych danych. Fallback 1.09 pozostaje obowiązkowy tam, gdzie drugi dostawca ma zgodne dane. Ograniczenia źródła nie są same w sobie defektem implementacji. Brak jakiejkolwiek rzeczywistej demonstracji obowiązkowej funkcji pozostaje blockerem odbioru.

Wcześniejsze zatwierdzenie z 2026-12-04: wszystkie aplikacyjne zadania workerów przez CrewAI Flow, w tym Python-only; Crews tylko dla AI; jeden trwały monitoring kroków Python/AI. Zachowane w BACKEND.md.


## Amendment approved 2026-12-09 — provider architecture

The following provider decisions supersede only the conflicting parts of 1.02 and 1.50; all other approved decisions remain in force:

| ID | Decision |
|---|---|
| 1.02-A | Alpaca Markets is primary for US stocks and ETFs. Twelve Data is optional/configurable. Both use one capability-based provider port. |
| 1.02-B | Routing is per instrument, exchange/MIC, data type, timeframe, historical coverage, freshness, feed, adjustment policy, quota, availability, cost and batch capability. |
| 1.02-C | Alpaca Market Data API only. No brokerage integration, account management or order execution. |
| 1.02-D | **Approved 2026-12-09:** free Alpaca development defaults to explicitly labelled IEX data. SIP is entitlement-gated and never implied by an IEX result. |
| 1.02-E | Fallback may not silently mix feed, adjustment, currency, timezone or methodology. Incompatible fallback is a typed outcome or a separately identified series. |
| 1.50-A | Zero paid market-data subscription is the default target. Capability and licensing limits are exposed; unsupported data is not fabricated. |

Additional approvals recorded 2026-12-09:

- IEX and SIP may coexist as separate explicitly identified series; they are never silently mixed.
- Versioned YAML stores non-secret routing priorities and policies; `.env` stores credentials and enablement.
- Yahoo Finance is removed from the provider architecture and is not an implemented, configured or fallback provider.
- Twelve Data Basic is accepted for non-commercial/internal use, subject to its documented limits and capability checks.
- MVP-1 capacity target is 1,000 instruments; 5,000 and 10,000 instruments remain future capacity studies.

This amendment authorizes preparation of the implementation change; it does not authorize deployment or merge.
