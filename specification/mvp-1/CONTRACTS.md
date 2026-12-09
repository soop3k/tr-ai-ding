# MVP-1 — projekt kontraktów

Proponowane szczegóły do uzgodnienia w OpenSpec i planie; zachować istniejące normatywne OpenAPI i Kafka envelope MVP-0, rozszerzyć schematy oraz generowany klient TypeScript, bez ręcznego driftu. JSON snake_case, UTC ISO8601, UUID, decimal jako uzgodniony lossless format, brak NaN/Infinity. RFC9457, same-origin HTTPS/proxy auth/CSRF/Origin. Wszystkie mutacje wymagają Idempotency-Key UUID, 202 dla job, Location, error codes, sanitized details. Bez WS/SSE.

## REST /api/v1
| Metoda i ścieżka | Wejście | Wyjście |
|---|---|---|
| GET /instruments/search | q, exchange?, type?, limit | wyniki provider search: symbol, exchange, currency, type, name, provider, capability; bounded, errors jawne |
| POST /instruments | provider, provider_symbol, exchange, type | 201 lub istniejący 200 Instrument; zweryfikuj identity |
| GET /instruments | q?, exchange?, type?, page | zapisane instrumenty, DRF pagination |
| GET /instruments/{id} | — | identity, provider mappings, capability |
| GET /sources | — | lista id/name/status/checked_at, bez sekretów |
| POST /sources/{id}/test | {} | 202 JobAccepted SOURCE_TEST |
| POST /imports | instrument_id, interval, history_days? lub from/to | 202 MARKET_IMPORT |
| GET /imports/{id} | — | requested/actual coverage, counts, issues, source info |
| GET /instruments/{id}/candles | interval, from/to, page | OHLCV z timestamp, source, basis, is_closed, quality; bounded range |
| GET /instruments/{id}/quote | — | price, currency, as_of, source, delayed/stale |
| GET /instruments/{id}/fundamentals | — | available metrics with units/as_of/source, missing/N/A |
| GET /analysis/configuration | — | sanitized defaults, available indicators, supported agents/models/parameter bounds |
| POST /analysis/technical-runs | instrument_id, interval, history, indicators | 202 TECHNICAL_ANALYSIS |
| POST /analysis/ai-runs | instrument_id, technical_run_id, agents?, model_overrides? | 202 AI_ANALYSIS |
| POST /analysis/runs | instrument_id, interval, history, indicators?, agents?, model_overrides? | 202 FULL_ANALYSIS |
| GET /analysis/runs/{id} | — | run, snapshot refs, effective config, validated output, quality/status |
| GET /analysis/runs/{id}/snapshot | — | immutable input metadata + bounded/paginated evidence (candles if requested) |
| GET /system/jobs | type/status/instrument/from/to/page | rozszerzenie istniejącej listy |
| GET /system/jobs/{id} | — | Job + result_ref, graph summary, progress, capabilities |
| GET /system/jobs/{id}/executions | page | istniejąca historia prób |
| GET /system/jobs/{id}/steps | — | logical steps/dependencies, status, timestamps, attempt refs, cost summary, trace |
| GET /system/jobs/{id}/steps/{key}/executions | page | immutable history, input/output refs, errors, traces |
| POST /system/jobs/{id}/retry | {} | 202 ten sam job, nowa generation, zachowane input/config i successful checkpoints |
| POST /system/jobs/{id}/cancel | {} | 202 accepted; 409 gdy terminalny lub niedozwolony stan; repeated same key idempotent |
| GET /system/jobs/statistics | from/to, granularity, type?, agent?, model? | counts, durations, retries/errors, cost/token aggregates, active agents |
| GET /llm/budget | — | daily/monthly limits, spent/reserved/uncertain/remaining, period boundaries, currency |
| GET /llm/usage/{id} | — | sanitized call metadata + payload jeśli zachowany, expiry indication |

Używamy istniejącego namespace /system/jobs z MVP-0 zamiast dodawać duplikat /jobs. Uzgodnić routing statycznego statistics przed dynamicznym {id}. Wyniki dostępne przez REST, nie surowe DB/Kafka. Payloady polecane jako kontrakt logiczny; dokładne maksima, enumy, precision i kompatybilność uzgodnić w OpenSpec.

Przykład request FULL_ANALYSIS:
```json
{"instrument_id":"00000000-0000-4000-8000-000000000001","interval":"1D","history_days":365,"indicators":[{"key":"ema","parameters":{"period":20}},{"key":"rsi","parameters":{"period":14}}],"agents":["technical","fundamental","synthesis"],"model_overrides":{}}
```
Identyczna intencja z nowym kluczem podczas aktywnego job zwraca istniejące job_id/generation; zapisuj powiązanie nowego klucza. Ten sam klucz z innym request -> 409. Nowy run po terminalnym statusie dozwolony. Parametry liczbowe bounded, from<to, history XOR range, tylko supported instrument/interval/capabilities, model/agents allowlist, graph dependencies poprawne, brak dowolnego kodu/promptu/API endpointu/sekretu. Dla istniejącego instrumentu ograniczony zakres danych jawny; brak całkowitego wsparcia -> typed error. 429 rate/budget, 503 temporary unavailable, 409 conflict, 400 invalid config, 404 missing. Asynchroniczny błąd w job status; nie zwracać 200 jako fałszywy wynik. Proponowane kody: PROVIDER_UNAVAILABLE, UNSUPPORTED_CAPABILITY, DATA_INSUFFICIENT, DATA_INCOMPATIBLE, RATE_LIMITED, LLM_BUDGET_EXHAUSTED, LLM_OUTPUT_INVALID, CANCELLED, RECOVERY_EXHAUSTED. Reuse shared error schema.

## Pydantic logical outputs
- Candle: instrument_id, interval, open/close time, O/H/L/C, volume?, currency, price_basis, source, fetched_at, is_closed, quality flags.
- IndicatorResult: indicator key/version, parameters, snapshot_id, values (timestamp/value or named series), unit, data_quality, evidence refs.
- AgentResult: schema_version, agent role, summary, trend (UP/DOWN/SIDEWAYS/UNKNOWN gdy ma zastosowanie), observations [{text,evidence_refs}], strengths, weaknesses, risks, missing_data; każda istotna obserwacja ma referencje do wejść; no BUY/SELL/SL/TP.
- AnalysisResult: run_id, snapshot_id, effective config/version, selected agents, validated agent results/refs, synthesis, evidence refs, limitations, scope FULL/EXPLICIT_SUBSET. FULL wymaga ukończonych wymaganych kroków; awaria nie generuje partial success. N/A dla nieadekwatnych fundamentów nie oznacza fikcyjnej wartości. Schema validation + cross-reference check w Python, nie obietnica prawdziwości interpretacji.
- Step: step_key, type PYTHON/AI, dependencies, status, attempt, started/finished, duration, result_ref, error, trace_id/span_id; AI-only model/token/cost, Python null/N/A.

## Kafka
Zachować envelope MVP-0 (message_id, message_type, message_kind, schema_version, correlation_id, causation_id, timestamp, source, payload; traceparent/tracestate headers), key=job_id, version=1, strict Pydantic union. Zachować system.commands/events i dotychczasowe consumer groups. Projekt:
| Topic | Typy wiadomości | Producent / konsument |
|---|---|---|
| market.commands | TestMarketDataSource, ImportMarketData | API/maintenance -> market worker |
| analysis.commands | RunTechnicalAnalysis, RunAIAnalysis, RunFullAnalysis | API/maintenance -> analysis worker |
| execution.events | ApplicationJobCompleted, ApplicationJobFailed, ApplicationJobInterrupted, ApplicationJobCancelled | workers/maintenance -> observability/future consumers |
| market.dlq, analysis.dlq | DeadLetterRecorded v1 | durable handler/outbox -> Kafbat |

Payload command: job_id,generation,attempt_in_generation; immutable business input/config z Job Registry (jeśli wymagany payload zawiera tylko jawnie walidowane dane). Event: job_id,generation,execution_id,status,result_ref? lub error_code, correlation; nie przenosić snapshotów ani promptów. Auto retry nowy message_id, same generation/correlation, causation poprzedniego, manual retry next generation. Ack po trwałym efekcie/inbox/outbox lub trwałej kolejnej próbie. Fencing chroni stale commands/results; duplikat no-op. Zachować ordering i przetestować rebalance/offsety. Nie dodawać topic per step. DLQ dla poison/invalid schema/nieprzetwarzalnego envelope po klasyfikacji, sanitized reason/topic/partition/offset/message_id jeśli bezpieczny, bez raw sekretów; durable handoff i dedup przed ack. Awaria DB/brokera nie oznacza poison. Błąd biznesowy zapisany w job nie trafia automatycznie do DLQ. Bez automatycznego replay DLQ i własnego ekranu.

## Konfiguracja
.env: enabled/priority/providers, klucze, timeout/retry/limity per source, historia defaulty per interval, concurrency, retencja; przykładowe nazwy env do uzgodnienia w OpenSpec zgodnie z istniejącymi konwencjami. LLM secrets tylko env; YAML (proponowane config/llm.yaml i native CrewAI agents/tasks YAML): default route/model, role/task overrides i fallback, allowed models/temperature/max_tokens/timeout, global daily/monthly USD limits, pricing source/version. Nie ustalono konkretnych kwot ani modeli; bezpieczne defaulty i jawna konfiguracja przed realnym wywołaniem, wymaga akceptacji użytkownika gdy koszt. Walidacja na startup, brak klucza = jawne NOT_CONFIGURED; .env.example bez sekretów. UI config read-only, per-run override w granicach allowlist. Żadnego zapisu sekretów do DB/snapshot/log/API. Nie dodawać zewnętrznych usług bez zgody.


## Provider routing contract amendment

`GET /sources` returns provider role, enabled state, supported market/data-type/interval capabilities, feed and adjustment modes, freshness class, latency, quota remaining/reset where available, request/batch counters, last error and fallback activity; never credentials. Instrument responses include canonical identity and provider mappings. Import and candle responses include selected provider, provider symbol, feed, price basis/adjustment, delayed/stale and quality fields. Import requests may include bounded `provider_policy`, `feed`, `adjustment` and freshness constraints; invalid or incompatible combinations return typed `UNSUPPORTED_CAPABILITY` or `DATA_INCOMPATIBLE`. Kafka commands carry validated route/config snapshots, not secrets.

The routing configuration is versioned and non-secret; provider credentials remain in `.env`. REST batch acquisition is required before optional streaming.
