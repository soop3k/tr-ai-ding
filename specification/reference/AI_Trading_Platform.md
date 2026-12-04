# AI Trading Intelligence Platform

**Specyfikacja produktu i architektury — v0.2**  
**Technologie:** Python, React, CrewAI, PostgreSQL, pgvector.  
**Status:** projekt koncepcyjny; wartości liczbowe i wybór dostawców są propozycjami do zatwierdzenia.

## 1. Wizja i cele

Platforma wspomagająca krótkoterminowe inwestowanie oraz naukę tradingu przez automatyczne pozyskiwanie danych, analizę techniczną, ocenę kontekstu makro/mikro, generowanie wyjaśnialnych rekomendacji i monitoring portfela. System ma mierzyć skuteczność strategii, a nie obiecywać zysków.

- Day trading i swing trading; horyzont od minut do tygodni.
- Początkowo akcje USA, docelowo inne giełdy, ETF i CFD; osobne reguły dla każdego rodzaju instrumentu.
- Automatyczna i ręczna analiza; rzeczywiste transakcje początkowo realizowane ręcznie.
- Paper trading, backtesting i porównanie wyników z benchmarkiem.
- Rozszerzalność źródeł danych, pluginów i agentów.

## 2. Architektura wysokiego poziomu

```mermaid
flowchart TD
  A[Market data APIs] --> D[Ingestion and normalization]
  B[News and company reports] --> D
  C[Economic calendar] --> D
  D --> DB[(PostgreSQL / TimescaleDB)]
  DB --> S[Stock screener]
  S --> T[Python technical plugins]
  DB --> M[CrewAI market intelligence]
  T --> R[Recommendation Crew]
  M --> R
  M --> V[(pgvector semantic memory)]
  V --> H[Historical retrieval / RAG]
  DB --> H
  H --> R
  R --> K[Deterministic risk engine]
  K --> P[Recommendations and portfolio]
  P --> E[Evaluation / paper trading]
  E --> DB
  P --> API[FastAPI / WebSocket]
  API --> UI[React UI]
```

Zasada: Python wykonuje obliczenia, CrewAI interpretuje kontekst, Risk Engine waliduje decyzje. LLM nie jest źródłem cen ani kalkulatorem wielkości pozycji. PostgreSQL jest źródłem prawdy; pgvector służy do wyszukiwania semantycznego.

## 3. Market Data Collector

### 3.1 Dane

OHLCV, bid/ask, waluta, giełda, identyfikator instrumentu, sektor i branża, kapitalizacja, płynność, status handlu, skład indeksów, daty wyników, dywidendy, splity. Interwały: 1m, 5m, 15m, 30m, 1h, 4h, 1d, 1w. Przechowywać ceny surowe i zasady korekt corporate actions.

### 3.2 Źródła (kandydaci)

| Dostawca | Zastosowanie |
|---|---|
| Alpaca Market Data | USA, REST i streaming |
| Massive (Polygon.io) | Dane giełdowe |
| Twelve Data | Różne rynki |
| Finnhub | Notowania, fundamentalne, newsy |
| Alpha Vantage | Dane historyczne i fundamentalne |
| yfinance | Prototypowanie, nie gwarantowany feed produkcyjny |
| Stooq | Dane historyczne, również GPW |

Zweryfikować ceny, licencje, limity, zakres giełd, opóźnienie, dostęp do historii i prawa do przechowywania. Nie wybrano jeszcze dostawcy.

### 3.3 Ingestion

- Nocny incremental backfill, aktualizacja universe i fundamentów.
- W sesji świece co 1–5 min; otwarte pozycje streaming lub możliwie szybki feed.
- Adaptery providerów z jednolitym kontraktem; retry, rate limiting, checkpointy, idempotencja, deduplikacja, walidacja OHLCV, wykrywanie luk i starych danych.
- UTC w bazie, kalendarze giełd, święta, DST, skrócone sesje, osobno pre/post-market.
- Przy niedostępności danych oznaczyć status i wstrzymać nowe rekomendacje.

## 4. Market Intelligence

Zbierać i analizować CPI, NFP, PKB, PMI, stopy, decyzje FED/ECB, wyniki, guidance, rekomendacje analityków, przejęcia, sankcje, regulacje, premiery, zmiany zarządów i wypowiedzi istotnych osób. Wiązać wydarzenia ze spółkami, branżami, sektorami i indeksami.

Źródła: Trading Economics, FRED, SEC EDGAR, Alpaca News, Finnhub, RSS, Investor Relations, FED/ECB. Każde źródło jako adapter. Zapisywać URL, identyfikator, datę publikacji, czas faktycznej dostępności, czas pobrania, wersję, wiarygodność, powiązania, sentyment, istotność, potencjalny horyzont oddziaływania i dowody. Deduplikować wiadomości; traktować treści zewnętrzne jako niezaufane dane, nie instrukcje dla agentów.

```json
{
  "event_type": "EARNINGS",
  "related_symbols": ["NVDA", "AMD"],
  "related_sectors": ["SEMICONDUCTORS"],
  "sentiment": "POSITIVE",
  "impact": "HIGH",
  "impact_score": 8,
  "expected_impact_hours": 24,
  "confidence": 0.82,
  "source_ids": ["news_123", "report_456"]
}
```

Przykład fikcyjny; confidence to ocena modelu, nie skalibrowane prawdopodobieństwo.

## 5. Stock Screener

Szybkie filtrowanie bez LLM: ATR, względny wolumen, średni obrót, spread, EMA20/50/200, RSI, MACD, breakout, momentum, siła wobec indeksu, wydarzenia i rekomendacje zewnętrzne. Ręczna i automatyczna watchlista; uzasadnienie wyboru i ranking.

Przykładowy funnel: 3000 instrumentów → 500 płynnych → 100 o podwyższonej zmienności → 30 z sygnałem → 10 analiz CrewAI → 3 potencjalne okazje. Liczby konfigurowalne, brak obowiązku generowania okazji.

## 6. Technical Analysis Engine

Analiza na danych liczbowych OHLCV, bez konieczności generowania obrazu wykresu. Wykres służy do prezentacji. Biblioteki: TA-Lib, NumPy, Pandas/Polars, SciPy, VectorBT, opcjonalnie scikit-learn.

| Kategoria | Pluginy / wskaźniki |
|---|---|
| Trend | EMA20/50/200, SMA, ADX, crossover, pullback |
| Momentum | RSI, MACD, stochastic, dywergencje |
| Poziomy | Support/resistance, breakout, retest, false breakout |
| Świece | Hammer, engulfing, doji, morning/evening star |
| Geometria | Head and shoulders, double top/bottom, triangle, flag, wedge |
| Zmienność | ATR, Bollinger Bands, squeeze |
| Wolumen | VWAP, RVOL, OBV, volume breakout |

Każda formacja niezależnym pluginem, rejestrowanym przez PluginRegistry. Parametry, wymagane świece, interwały, wersja, warunki potwierdzenia i unieważnienia, poziomy wejścia/wyjścia. Oddzielić detektor sygnału od strategii transakcyjnej (reguły wejścia, wyjścia i ryzyka). Analizować zamknięte świece; sygnały intrabar oznaczać jako wstępne.

```python
class TechnicalAnalysisPlugin(ABC):
    @abstractmethod
    def metadata(self) -> PluginMetadata: ...
    @abstractmethod
    def analyze(self, context: AnalysisContext) -> list[TechnicalSignal]: ...
```

```json
{
  "plugin": "ema20_pullback", "version": "1.0.0",
  "symbol": "NVDA", "timeframe": "5m", "signal": "BULLISH",
  "signal_strength": 75, "entry_zone": {"min": 142.5, "max": 143.0},
  "stop_loss": 141.5, "take_profit": 146.0,
  "support": 141.8, "resistance": 146.2,
  "confirmation_required": true,
  "evidence": {"price_above_ema20": true, "relative_volume": 1.8, "rsi": 58}
}
```

Przykład fikcyjny. Kontrakt produkcyjny musi też zawierać timestamp, identyfikator snapshotu danych i jednostki.

## 7. CrewAI — agenci i orkiestracja

CrewAI Flows koordynuje etapy Python i Crews. Scheduler i workery odpowiadają za trwałe uruchamianie, timeouty, retry i kontrolę współbieżności.

| Agent | Odpowiedzialność |
|---|---|
| Macro Economic Analyst | Makro i kalendarz |
| Sector Analyst | Kondycja branży i sektora |
| Company Analyst | Informacje dotyczące spółki |
| News & Sentiment Analyst | Sentyment, powiązania i dowody |
| Technical Analyst | Interpretacja wyników pluginów |
| Multi-Timeframe Analyst | Zgodność interwałów |
| Historical Intelligence Agent | Wyszukiwanie podobnych historycznych przypadków |
| Strategy Analyst | Scenariusz inwestycyjny |
| Strategy Critic | Kontrargumenty, konflikty, jakość danych |
| Recommendation Agent | Końcowy ustrukturyzowany wniosek |
| Portfolio Analyst | Zmiana kontekstu otwartych pozycji |
| Performance Analyst | Ocena skuteczności i raportowanie |

Market Intelligence Crew i Technical Analysis Crew działają niezależnie, Recommendation Crew scala wyniki, Historical Intelligence dostarcza przykłady, Risk Engine zatwierdza lub odrzuca. Nie tworzyć LLM agenta per formacja: pluginy Python są szybsze, deterministyczne i testowalne. Agenci używają typowanych narzędzi, ograniczonego dostępu i walidowanych odpowiedzi Pydantic. Rejestrować model, wersję promptu, tokeny, koszt, źródła, wejścia i wyjścia.

## 8. Historical Intelligence & Semantic Memory (RAG)

### 8.1 Cel

Zapisywać wszystkie strukturalne wyniki LLM w PostgreSQL oraz embeddingi wybranych treści w pgvector. Pozwala to semantycznie porównywać obecny kontekst rynkowy, uzasadnienia sygnałów i historyczne analizy. Dane liczbowe porównywać osobno przy użyciu filtrów i odległości cech. Nie utożsamiać podobieństwa semantycznego z prawdopodobieństwem zysku.

### 8.2 Co zapisywać

| Obiekt | PostgreSQL | pgvector |
|---|---|---|
| OHLCV, wskaźniki i poziomy cen | Tak | Nie domyślnie |
| Analiza agenta, wnioski, dowody | Tak | Embedding treści |
| Newsy, raporty i makro | Tak / object storage | Embedding fragmentów |
| Rekomendacja i uzasadnienie | Tak | Embedding uzasadnienia |
| Wynik transakcji / paper trade | Tak | Nie jako cecha wyszukiwania |
| Historyczny case | Tak | Embedding opisu stanu sprzed decyzji |

Dokument wektorowy ma ID rekordu źródłowego, typ, symbol, sektor, interwał, horyzont, timestamp dostępności, wersję modelu embeddingowego i hash treści. Nie zapisywać ukrytego rozumowania modelu; zapisywać finalne wyniki, jawne uzasadnienia i dowody.

### 8.3 Przepływ zapisu i odczytu

```mermaid
flowchart TD
  A[LLM structured result] --> B[Schema validation]
  B --> C[(PostgreSQL: canonical result)]
  C --> D[Embedding worker]
  D --> V[(pgvector)]
  Q[New market situation] --> F[Metadata filters and embedding]
  F --> V
  V --> H[Top K historical cases]
  H --> J[Join historical outcomes from SQL]
  J --> R[Recommendation Agent + Strategy Critic]
  R --> K[Risk Engine]
```

1. Zapis wyniku LLM i źródeł w SQL; asynchroniczne tworzenie embeddingu z retry i deduplikacją.
2. Budowa zapytania z obecnego kontekstu, bez przyszłych informacji.
3. Filtry: horyzont, interwał, sektor, reżim rynku, kierunek, data dostępności i minimalna jakość.
4. Wyszukiwanie top-K po cosine similarity; opcjonalny hybrid search (pełnotekstowy + semantyczny).
5. Reranking na podstawie cech liczbowych (ATR, RVOL, odległość od EMA, trend indeksu, spread), z normalizacją cech.
6. Pobranie rzeczywistych outcome z SQL; statystyki próby, rozkład zwrotów, koszty, win rate, expectancy, nie tylko udane przykłady.
7. Przekazanie agentowi źródeł, podobieństwa, różnic i ograniczeń. Przy małej próbie oznaczyć brak wystarczających dowodów.

Przykład: odbicie od EMA20, wysoki RVOL, pozytywny sentyment półprzewodników. Wyszukujemy przypadki podobnego kontekstu, następnie filtrujemy po porównywalnym horyzoncie i reżimie oraz odczytujemy wynik po kosztach. Agent nie może wymyślać statystyk.

### 8.4 Model danych

- `agent_analysis`: id, run_id, agent, model, prompt_version, structured_output, summary, evidence_ids, created_at, available_at.
- `semantic_document`: id, entity_type, entity_id, content, metadata, embedding, embedding_model, content_hash, available_at.
- `historical_case`: id, instrument_id, strategy_version, signal_time, feature_snapshot, context_summary, recommendation_id.
- `case_outcome`: case_id, evaluated_at, entry/exit, net_return, R_multiple, MAE, MFE, status, execution_assumptions.
- `retrieval_run`: query_id, filters, embedding_version, retrieved_ids, scores, outcome_snapshot, timestamp.

W pgvector zacząć od exact search, przy wzroście skali rozważyć HNSW. Wymiar embeddingu zgodny z wybranym modelem. Zmiana modelu wymaga wersjonowania i ponownej indeksacji; nie porównywać bezpośrednio wektorów z różnych przestrzeni.

### 8.5 Feedback loop i ochrona przed look-ahead bias

Po zakończeniu horyzontu przypisać outcome do historycznego przypadku. Nie zmieniać pierwotnego embeddingu przez dopisywanie rezultatu — wynik nie może wpływać na to, czy przypadek zostanie znaleziony. W backteście używać wyłącznie rekordów i outcome dostępnych przed symulowanym czasem decyzji. Model LLM może znać przyszłe zdarzenia z treningu; historyczną ocenę LLM traktować ostrożnie i potwierdzać prospektywnym paper tradingiem. Nie aktualizować automatycznie strategii produkcyjnych na podstawie pojedynczych rezultatów.

Porównanie A/B/C/D: techniczna bez AI / techniczna + LLM / + critic / + pamięć semantyczna. Ocenić przyrost skuteczności po kosztach oraz jakość retrieval, stabilność, koszty i opóźnienie.

## 9. Recommendation Engine

Wejścia: sygnały pluginów, wiele interwałów, ocena rynku, wydarzenia, historical retrieval, skuteczność strategii, ekspozycja i konfiguracja ryzyka.

Akcje: BUY (wejście long), SHORT (wejście short), SELL (zamknięcie/redukcja long), COVER (zamknięcie short), HOLD, WAIT, AVOID. SHORT niedostępny dla instrumentów bez odpowiedniej możliwości handlu.

Wynik: instrument, kierunek, strategia i wersja, horyzont, entry zone/trigger, SL, TP, warunek unieważnienia, ważność, wielkość pozycji po walidacji, R/R, dowody techniczne, makro/mikro, kontrargumenty, podobne przypadki, jakość danych i timestamp. Nie wymuszać rekomendacji BUY/SELL.

Przykład fikcyjny: NVDA, BUY warunkowy po potwierdzeniu świecy, entry 143 USD, SL 141.50, TP 146, R/R 1:2 przed kosztami, horyzont 2–4 h. Nie jest to aktualna rekomendacja.

Cykl życia: DETECTED → ANALYZED → WAITING_FOR_ENTRY → ACTIVE → CLOSED; alternatywnie REJECTED, EXPIRED, INVALIDATED. Rekomendacja i rzeczywista pozycja mają odrębne stany. Historia append-only, powiązanie wersji; brak nadpisywania wcześniejszych decyzji.

## 10. Risk Management Engine

Deterministyczna walidacja, niezależna od LLM. Przykładowe ustawienia testowe: kapitał 10 000 PLN, ryzyko 1% na transakcję, max 20% kapitału na pozycję, 3% limit straty dziennej, R/R 1:2, max 5 pozycji, sektor 30%, dźwignia wyłączona, blokada 30 min przed istotnym wydarzeniem. Parametry do zatwierdzenia, nie zalecenia inwestycyjne.

Dla pozycji long bez dźwigni:

```
risk_budget = equity * risk_pct
risk_per_share = abs(entry - stop_loss) + estimated_cost_per_share
quantity = floor(min(risk_budget / risk_per_share,
                     max_position_value / entry,
                     available_cash / entry))
```

Uwzględniać FX, spread, prowizje, slippage, wielkość lota, korelację i istniejącą ekspozycję. Stop-loss nie gwarantuje ceny wykonania; luki i awarie mogą zwiększyć stratę. Blokada przy stale data, niepoprawnych poziomach, przekroczeniu limitów, braku płynności lub braku dostępu do short. Nie zastępuje zleceń ochronnych u brokera.

## 11. Portfolio Management

Dwa niezależne portfele: Real Portfolio (ręcznie rejestrowane faktyczne transakcje) i Paper Portfolio (symulowane zlecenia). Dodatkowo rejestr wszystkich sygnałów z hipotetycznymi wynikami, bez zakładania, że każda rekomendacja została zrealizowana.

Dane: fills, cena/czas, ilość, waluta, koszty, strategia, SL/TP, aktualna wartość, realized/unrealized P&L, planowany czas wyjścia, historia zmian. Obsłużyć częściowe zamknięcia i różnicę między rekomendowaną a rzeczywistą ceną.

Monitoring niezależny od pięciominutowego cyklu CrewAI: cena, SL/TP, czas wyjścia, zmiana trendu, przeciwne sygnały, newsy, koniec sesji, invalidation. Alerty: ENTRY_TRIGGERED, STOP_LOSS_REACHED, TAKE_PROFIT_REACHED, EXIT_WINDOW_APPROACHING, TREND_REVERSAL, IMPORTANT_NEWS, STRATEGY_INVALIDATED, MARKET_DATA_UNAVAILABLE. Deduplikacja alertów, potwierdzenie odczytu, kanał UI, opcjonalnie e-mail/Telegram. Nie deklarować natychmiastowości bez feedu o odpowiednim opóźnieniu.

## 12. Procesy automatyczne

| Flow | Harmonogram | Przebieg |
|---|---|---|
| Daily Market Preparation | Po sesji / w nocy | Universe, backfill, walidacja, newsy, kalendarz, screener, watchlista, briefing |
| Intraday Analysis | Co 5 min podczas sesji | Nowe świece, pluginy, wykrycie zmiany, kontekst, RAG, CrewAI, risk, zapis i UI |
| On-Demand Analysis | Ręcznie | Symbol, okres, interwał, horyzont, pluginy i parametry, opcjonalny kontekst; wyniki i historia |
| Portfolio Monitoring | Zdarzeniowo | Aktualizacja P&L, alerty SL/TP, analiza zmiany strategii |
| Post-Market Evaluation | Po sesji i po upływie horyzontu | Ocena sygnałów, statystyki, raport, case outcome |

Nie wywoływać LLM co 5 minut dla każdego instrumentu bez zmian; cache oceny makro/sektorowej, wyzwalanie po zmianie sygnału lub kontekstu. Uwzględniać TTL analiz i wymuszać odświeżenie, gdy dowody są stare. Zapobiegać nakładaniu się cykli.

## 13. Dane i storage

PostgreSQL (opcjonalnie TimescaleDB), pgvector, Redis (cache/kolejki), Parquet/DuckDB dla dużych archiwów, opcjonalny object storage. Tabele: Instrument, MarketCandle, MarketEvent, EconomicCalendarEvent, TechnicalSignal, MarketAssessment, AnalysisRun, AgentExecution, DataSource, Watchlist, PluginConfiguration, StrategyVersion, Recommendation, RecommendationHistory, PortfolioPosition, TradeFill, Alert, BacktestRun, StrategyPerformance oraz encje RAG z rozdziału 8.

Przykładowa skala: 500 spółek × 2 lata × 252 sesje × 390 świec 1m = 98 280 000 rekordów (~9.83 GB przy założeniu 100 B/rekord, bez indeksów, backupów i innych danych). Przy 5m ~19.66 mln rekordów. Partycjonowanie czasowe i indeksy instrument/timeframe/timestamp; pomiar rzeczywistego zużycia.

## 14. React UI

| Widok | Funkcjonalność |
|---|---|
| Dashboard | Rynek, P&L, otwarte pozycje, okazje i alerty |
| Market Overview | Indeksy, sektory i sentyment |
| Screener / Watchlist | Ranking, filtry, przyczyna selekcji, ręczny wybór |
| Recommendations | BUY/SHORT/WAIT itd., ważność, R/R, status |
| Technical Analysis | Symbol, zakres, interwał, pluginy, konfiguracja |
| Stock Details | Świece, wskaźniki, poziomy SL/TP/entry, historia i dowody |
| Portfolio | Real/paper, P&L, plan wyjścia, fills |
| Economic Calendar / News | Wydarzenia, źródła, wpływ na instrumenty |
| Historical Intelligence | Podobne przypadki, similarity, różnice, outcomes |
| Backtesting / Strategy Performance | Wyniki dzień/tydzień/miesiąc, benchmark, porównanie strategii |
| Agent Monitor | Status zadań, błędy, koszty, wersje, tracing |
| Settings | Źródła, ryzyko, pluginy, modele, harmonogramy |

Dashboard aktualizowany przez WebSocket; widoczne timestamp i opóźnienie danych. Zielony/czerwony oznaczają P&L, osobny status (np. pomarańczowy i ikona zegara) oznacza zbliżające się wyjście. Wykresy TradingView Lightweight Charts. UI pokazuje argumenty za/przeciw, linki do źródeł, wersje strategii i osobno symulowane oraz rzeczywiste wyniki. Nie pokazywać hipotetycznej ścieżki ceny jako pewnej prognozy.

## 15. Backtesting i pomiar skuteczności

VectorBT lub własny silnik zdarzeniowy do symulacji złożonych zleceń. Testy na różnych instrumentach, interwałach i reżimach, koszty, spread, slippage, FX, realne reguły fill, benchmark, train/test i walk-forward. Gdy w jednej świecy dotknięto SL i TP, potrzebne dane dokładniejsze lub konserwatywna reguła rozstrzygnięcia. Wyeliminować look-ahead, survivorship bias i overfitting. Używać historycznego universe i informacji point-in-time.

Metryki: win rate, profit factor, expectancy, max drawdown, Sharpe, average win/loss, frequency, holding time, net return, benchmark return, R-multiple, MAE/MFE, liczba próbek. Ranking dzień/tydzień/miesiąc z osobnym oznaczeniem wyników backtest, paper i real. Porównanie wersji strategii i udziału LLM/RAG w wynikach. Nie wybierać strategii tylko na podstawie win rate.

## 16. Stos technologiczny

| Warstwa | Technologie |
|---|---|
| Backend | Python, FastAPI, Pydantic, SQLAlchemy, Alembic |
| AI | CrewAI Flows, Crews, wymienny provider LLM i embeddingów |
| Analytics | TA-Lib, Pandas/Polars, NumPy, SciPy, VectorBT |
| Jobs | APScheduler na start, docelowo Celery/Redis lub trwała kolejka |
| DB | PostgreSQL, pgvector, opcjonalnie TimescaleDB |
| UI | React, TypeScript, Vite, TanStack Query/Table, Tailwind, shadcn/ui, Lightweight Charts, Recharts |
| Tests | Pytest, Playwright, testy kontraktów providerów |
| Deploy | Linux, Docker Compose, Nginx, GitHub Actions |
| Observability | OpenTelemetry, opcjonalnie Prometheus/Grafana |

Modularny monolit, oddzielne workery danych i CrewAI, scheduler, API, React, DB, Redis. Propozycja na początek: jeden VPS 4 vCPU/8 GB RAM/SSD przy zewnętrznym LLM; zweryfikować load testem i wolumenem historii.

## 17. Repozytorium

```text
ai-trading-platform/
  backend/
    app/
      api/ core/ database/
      market_data/providers/ ingestion/ normalization/
      market_intelligence/news/ economic_calendar/ sentiment/
      screener/
      technical_analysis/core/ plugins/
      ai/agents/ crews/ flows/ tools/ prompts/
      historical_intelligence/ embeddings/ retrieval/ evaluation/
      recommendations/ risk_management/ portfolio/
      backtesting/ notifications/ scheduler/
    tests/unit/ integration/ e2e/
    pyproject.toml
  frontend/src/components/ features/ pages/ hooks/ api/ types/
  frontend/package.json
  infrastructure/docker/ nginx/
  docs/architecture/ requirements/ adr/ strategies/
  openspec/
  docker-compose.yml
  .env.example
  README.md
```

Monorepo, Spec-Driven Development z OpenSpec; każda capability ma spec, scenariusze akceptacyjne, plan implementacji i testy.

## 18. Wymagania niefunkcjonalne

- Cykl analizy krótszy od interwału, pomiar p95, limity współbieżności.
- Retry, timeout, circuit breaker, monitoring kolejek, restart bez utraty stanu.
- Walidacja świeżości/kompletności, brak sygnału przy niepoprawnych danych.
- Audyt wejść, wersji danych, agentów, modeli, promptów, retrieval i decyzji.
- Bezpieczeństwo: TLS, auth, secrets poza kodem, najmniejsze uprawnienia, brak kluczy brokerskich w LLM.
- Backup i test odtworzenia; retencja, prawa do danych i raportów.
- Koszty: budżety per provider/agent/dzień, metryki tokenów, cache, limity.
- Testy pluginów bez LLM, replay, mock API, regresja promptów, testy temporal leakage, testy RAG i E2E.

Przykład kosztów: 30 spółek × 78 cykli × 5 wywołań × 21 sesji = 245 700 wywołań/miesiąc. Przy hipotetycznym koszcie 0.005 USD/wywołanie: 1228.50 USD; przy 10% cykli wymagających LLM: 122.85 USD. Nie jest to cennik modelu; nie obejmuje embeddingów, retry ani feedu.

## 19. API — propozycja kontraktów

| Metoda | Endpoint | Cel |
|---|---|---|
| GET | /instruments | Universe |
| GET | /market/candles | OHLCV |
| GET | /screener | Ranking |
| POST | /analysis/runs | Uruchomienie analizy (job ID) |
| GET | /analysis/runs/{id} | Status i wyniki |
| GET | /recommendations | Lista sygnałów |
| GET | /recommendations/{id}/similar-cases | Historyczne analogie |
| POST | /portfolio/fills | Rejestr transakcji |
| GET | /portfolio/positions | Pozycje |
| POST | /backtests | Backtest job |
| GET | /strategies/performance | Metryki |
| GET | /events | Kalendarz i wiadomości |
| WS | /ws | Aktualizacje i alerty |

Paginacja, typowane błędy, idempotency key dla zapisów, wersjonowanie API, filtrowanie i auth.

## 20. MVP i roadmapa

1. **Foundation:** jeden provider, około 100 spółek USA, 5m/15m/1h/1d, PostgreSQL, FastAPI, wykres, watchlista.
2. **Technical analysis:** EMA20 pullback, RSI, support/resistance, volume breakout, ATR (P0); MACD i świece (P1). Screener, on-demand, podstawowy backtest.
3. **CrewAI:** Market Context, Technical, Strategy, Critic, Recommendation; typowane wyniki i risk validation.
4. **Paper trading i portfel:** fills, SL/TP, wyniki, historia i alerty.
5. **Continuous intelligence:** 5-min cykl, streaming pozycji, kalendarz, briefing, koszty.
6. **Semantic memory:** pgvector, embedding worker, historyczne przypadki, retrieval, feedback loop i pomiar przyrostu jakości. Można rozpocząć zapis wyników już w etapie 3, aby budować historię.
7. **Advanced:** dodatkowe giełdy, strategie, optymalizacja, integracja brokerska po osobnej walidacji.

## 21. Checklist — do dospecyfikowania

### Zakres inwestycyjny
- [ ] Giełdy, instrumenty, universe i liczba spółek.
- [ ] LONG/SHORT, sesja regularna lub pre/post-market.
- [ ] Horyzonty, częstotliwość analiz, interwały i czas ważności.

### Dane
- [ ] Dostawca, budżet, licencje, historia, opóźnienie, limity i fallback.
- [ ] Źródła newsów, makro i rekomendacji analityków.
- [ ] Reguły korekt cen, braków i aktualności danych.

### Strategie i ryzyko
- [ ] Pierwsze pluginy, formalne warunki entry/exit/confirmation/invalidation.
- [ ] Ranking, konflikty sygnałów, reguły SL/TP i horyzonty.
- [ ] Kapitał, maksymalne straty, ekspozycja, koszty i FX.
- [ ] Reguły paper fills, real portfolio, ewentualne integracje brokera.
- [ ] Kryteria dopuszczenia strategii po out-of-sample i paper trading.

### AI i pamięć semantyczna
- [ ] Provider LLM, modele, budżet, kontrakty, prompty i role.
- [ ] Embedding model, wymiar, koszt, języki, wersjonowanie.
- [ ] Granularność dokumentów, metadata, top-K, threshold, hybrid search.
- [ ] Wagi cech liczbowych, reżimy rynku, minimum próby.
- [ ] Definicja historycznego case i outcome, temporal filters.
- [ ] Metryki retrieval i eksperymenty z/bez RAG.

### UI i eksploatacja
- [ ] Użytkownicy/auth, alerty, odświeżanie i widoki.
- [ ] SLO, backup, retencja, monitoring i budżet infrastruktury.
- [ ] Licencje danych, bibliotek i przechowywania treści.

## 22. Przykładowe kryteria akceptacji

- Dodanie nowego pluginu bez zmiany orkiestratora; test na zestawie znanych świec.
- Ponowny import tych samych danych nie tworzy duplikatów.
- Nieaktualny feed blokuje nowe rekomendacje i pokazuje alert.
- Wynik agenta niespełniający schematu nie staje się rekomendacją.
- Risk Engine odrzuca pozycję przekraczającą limit niezależnie od LLM.
- Sygnał i jego wszystkie wersje są odtwarzalne z zapisanych danych.
- Wyszukiwanie historyczne nie widzi przypadków ani outcome niedostępnych w chwili decyzji.
- Rekomendacja pokazuje podobne przypadki i ich źródła albo jawnie informuje o braku wystarczającej próby.
- Poziom SL/TP aktualizuje status niezależnie od dostępności LLM.
- Dashboard rozróżnia wyniki rzeczywiste, paper i backtest oraz wskazuje opóźnienie danych.

## 23. Dokumentacja referencyjna

- CrewAI: https://docs.crewai.com/
- TA-Lib: https://ta-lib.org/
- VectorBT: https://vectorbt.dev/
- pgvector: https://github.com/pgvector/pgvector
- Alpaca: https://docs.alpaca.markets/
- FastAPI: https://fastapi.tiangolo.com/
- Lightweight Charts: https://tradingview.github.io/lightweight-charts/

Linki referencyjne; aktualne wersje, ceny, dostępność funkcji i licencje wymagają potwierdzenia przed implementacją.

## 24. Najważniejsze decyzje

Python do matematyki, CrewAI do interpretacji, React do prezentacji, PostgreSQL jako źródło prawdy, pgvector jako semantyczna pamięć historyczna, RAG do dostarczania dowodów, Risk Engine do deterministycznych ograniczeń, backtesting i paper trading do weryfikacji. System nie gwarantuje zysków. Przykładowe parametry nie są indywidualną poradą finansową.
