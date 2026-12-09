# MVP-1 — model logiczny PostgreSQL

Projekt do uzgodnienia z rzeczywistymi migracjami MVP-0 w uzgodnieniu OpenSpec i planu. Jedna baza public, prefiksy właściciela, UUID dla identyfikatorów domenowych/run, BIGINT dla wysokiej liczności, TIMESTAMPTZ UTC, DECIMAL dla cen i kosztów, JSONB dla wersjonowanych struktur. Nie tworzyć zastępczych jobs/inbox/outbox. Moduły czytają przez porty, nie przez cross-domain ORM.

| Tabela logiczna | Pola i reguły |
|---|---|
| market_data_instrument | id PK, ticker, exchange/MIC, currency, type STOCK/ETF, name, timezone, optional ISIN, created/updated; unique canonical venue+ticker+type; indeks search |
| market_data_provider_symbol | instrument_id, provider_id, provider_symbol, venue, verification status/time; unique provider+provider_symbol+venue, unique instrument+provider+venue; nie mapować na podstawie tickera bez giełdy |
| market_data_source_status | provider_id PK, status, checked_at, capabilities JSONB, latency, sanitized error, observed limits; env jest źródłem konfiguracji, nie DB |
| market_data_candle | id, instrument_id, interval, open_time, close_time, O/H/L/C, volume nullable, currency, price_basis, is_closed, provider_id, fetched_at, quality flags; unique instrument+interval+open_time+price_basis, indeks range DESC; korekty upsert z provenance, żadnego nadpisania niespójnej metodologii |
| market_data_quote | instrument_id, source, as_of, price, currency, delayed/stale, fetched_at; latest lookup indeks instrument/as_of |
| market_data_fundamentals | id, instrument_id, source, as_of, fetched_at, normalized metrics JSONB wraz z walutą/jednostką/okresem i missing flags; indeks instrument/as_of |
| market_data_import_run | id, job_id ref, instrument, requested/actual ranges, interval, providers, inserted/updated/missing counts, issues, timestamps; idempotent finalization per job/step |
| technical_analysis_result | id, analysis_run_id lub technical job ref, snapshot_id, indicator key/version, params, timestamp, values, evidence refs, quality; unique logical step effect key |
| analysis_run | id, job_id unique ref, instrument, type, requested scope, effective config snapshot, input_snapshot_id, result schema version, final validated JSON, state/result refs, created/finished; nie nadpisuj zakończonych wyników |
| analysis_snapshot | id, instrument metadata, exact normalized candle/fundamental/quote inputs used, source/time/price_basis, config and algorithm/prompt versions, schema version, content_hash, created_at; immutable, dedup treści opcjonalny bez utraty identyfikacji run |
| analysis_agent_result | id, run_id, step_id, agent role, schema version, validated output, evidence refs, effective model, config version; unique accepted result per logical step/run; historia prób w jobs/llm |
| jobs_step | job_id, stable step_key, type PYTHON/AI, dependencies, state, accepted attempt/result ref, timestamps; unique job+step_key; graph zapisany z wersją flow |
| jobs_step_execution | id, job_id/step_key, generation, attempt, execution/fence ref, status, input/output refs, timing, trace_id/span_id, sanitized error; unique job+step+generation+attempt; append-only terminal history |
| llm_usage | id, run/job/step/attempt refs, provider/model, request id, status, prompt/completion tokens nullable, currency USD, estimated/reserved/settled cost, pricing version, latency, trace, created_at; unique invocation identity, indeks date/model/agent |
| llm_call_payload | usage_id unique ref, sanitized instructions/input/output, expiry; oddzielna retencja; brak secrets/hidden reasoning |
| llm_budget_bucket | period kind DAY/MONTH, start, currency, reserved/spent/uncertain amount, revision; unique period+start; atomowa rezerwacja obu limitów i settlement |
| llm_usage_aggregate | okres/model/agent, calls/errors/tokens/cost/unknown; idempotent aggregation przed cleanup |
| messaging_dead_letter | jeżeli wymagane dla trwałego dedup/publication: source topic/partition/offset unique, sanitized metadata, reason, outbox event ref; fizyczny model zależy od istniejącego mechanizmu |

Relacje pomiędzy modułami przez stabilne identyfikatory/referencje; lokalne FK gdzie właściwe, cross-module FK tylko zgodnie z uzgodnioną polityką MVP-0. Nie tworzyć tabel wyłącznie dlatego, że występują w projekcie: można wykorzystać kompatybilne istniejące rekordy. Każdy logiczny step posiada atomic checkpoint + idempotent effect. Żadnej transakcji podczas network/LLM. Rozszerzyć unikalność aktywnego job o canonical fingerprint (atomic, partial index lub równoważne), uwzględnić CANCEL_REQUESTED. HTTP idempotency keys pozostają odrębnym mechanizmem; dla dedup wielu intencji utrzymać mapowanie każdego klucza na zaakceptowany job. Uzgodnić migrację statusów, CHECK constraints i cleanup z istniejącymi MVP-0 job/execution.

## Retencja (1.30)
| Kategoria | Default |
|---|---|
| Notowania, wyniki analiz, niezmienne snapshoty | bezterminowo |
| Historia procesów i kroków MVP-1 | 90 dni od terminalnego statusu |
| Pełne sanitized prompty/odpowiedzi LLM | 30 dni |
| Statystyki kosztów/tokenów | bezterminowo |
| Logi i trace infrastrukturalne | 7 dni |

Konfigurowalne okresy. Zachować niezbędny audyt analizy (dokładne dane wejściowe, efektywną konfigurację, identyfikowalną wersję promptów/instrukcji, zwalidowane wyniki i dowody, koszty, statusy wymagane do audytu) niezależnie od usunięcia technicznych raw payloadów. Nigdy nie usuwaj aktywnych run, niewysłanego outbox, danych potrzebnych do retry/recovery lub referencji niezbędnych do odtworzenia. Przed usunięciem technicznych rekordów zachowaj agregaty i niezbędne odnośniki; nie kasuj biznesowych snapshotów kaskadą. Cleanup przez istniejący mechanizm utrzymaniowy, test clock i bounded batches, bez schedulera rynkowego MVP-3. W G1 uzgodnić kompatybilność z 30-dniową retencją systemowych jobów MVP-0 i okres inbox/outbox względem replay. Retencja nie zastępuje backupu.


## Provider architecture amendment

Extend the logical model without changing PostgreSQL: add `market_data_provider_capability` for provider/market/data-type/interval/coverage/freshness/feed/adjustment/entitlement/limit observations; add `market_data_request_ledger` for canonical request fingerprints, deduplication, page tokens and checkpoints; and add `market_data_import_batch` for bounded multi-symbol partitions. Make source status scoped by provider and feed/market. Candle and quote provenance must include provider symbol, feed identity, adjustment basis, delayed/stale state, adapter version and fetch time. Candle uniqueness includes feed and adjustment identity. Import runs store selected route, fallback decisions, request/quota observations and checkpoints. Immutable analysis snapshots retain the exact route and methodology. Do not duplicate identical observations solely because another provider was queried.
