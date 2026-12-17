# Architektura i kontrakty
## 1. Logiczny przepływ
Scheduler -> istniejący Job Registry/outbox -> provider routing/acquisition -> OHLCV PostgreSQL -> cache wspólnych wskaźników/pivotów -> Universe Selector -> Pattern Engine/Technical Engine -> Scanner -> watchlista/terminal. Używać istniejących kontraktów MVP-1/2, nie powielać ścieżek. Selekcja lekka poprzedza akwizycję pełnej historii kandydatów. Ręczna watchlista priorytetowa także spoza selekcji. Backend niezależny od przeglądarki.
## 2. Harmonogramy
| Zadanie | Default | Wejście/wyjście |
|---|---|---|
| Katalog grup | Raz na dobę | Dostępne instrumenty i członkostwo, as-of, źródło |
| Nocny import | Po sesji | Checkpointy, zakres braków i korekt; przyrostowy upsert |
| Universe Selector | 15m w sesji | Bounded batch lekkich danych, lista selekcji i powody |
| Aktualizacja danych | 5m w sesji | Ręczna, automatyczna i wyselekcjonowany zbiór (deduplikacja) |
| Analiza/skan | Po zakończeniu aktualizacji 5m | Nowa/skorygowana zamknięta świeca; 1h tylko gdy dostępna; wyniki i rotacja |
| Retencja | Raz dziennie poza sesją | Usunięcie operacyjnych rekordów wg polityki |
Zależności: nie zaczynaj analizy niezatwierdzonych danych. Równoległość między różnymi zadaniami tylko przy bezpiecznej zależności i budżecie. Kalendarz venue, sesja podstawowa domyślnie, UTC w DB, zone venue przy harmonogramie; weekend, święto, DST, skrócona sesja. Nie uruchamiać zaległych cykli po kolei po restarcie: coalesce do najnowszego należnego cyklu, uzupełnij braki. Trwały lease/claim w istniejącym job registry, stabilny klucz (typ, scope, scheduled_slot, config_version), retry z backoff/jitter i Retry-After, zwolnienie lease po timeout. Stany queued/running/succeeded/partial/failed/skipped. Ręczne zadania te same mechanizmy; globalne wstrzymanie blokuje nowe automatyczne uruchomienia, nie przerywa zapisów trwającego cyklu; jawnie ręczne akcje pozostają dostępne. Wznowienie od checkpointu, brak fałszywych sukcesów.
## 3. Dane i provenance
Identyfikacja serii: instrument UUID, venue, provider, feed, waluta, adjustment, interwał; nie mieszaj niespójnych danych. UTC open/close timestamp, source timestamp, ingested/revision timestamp. Świeca zamknięta wg kalendarza i typu interwału; stan partial, stale, unavailable, error oddzielnie. Paginacja 500 świec z MVP-2 nie ogranicza warmup. Zapis wersjonowanych referencji do istniejącego snapshotu lub immutable candle revisions; gdy źródłowy upsert nadpisuje świecę, zachować potrzebną rewizję lub wykorzystać istniejący snapshot zgodnie z MVP-2; nie kopiować pełnych szeregów na cykl. Korekta po fakcie może wywołać nowy wynik, nie zmienia pierwotnego as-of. Ślad detekcji zawiera detectedAt i anchorTime niezależnie.
## 4. Model logiczny (nazwy do dopasowania w OpenSpec)
| Encja | Klucz, najważniejsze pola |
|---|---|
| Schedule | id, kind, scope, interval/calendar, enabled, timezone, config version, nextRun |
| ScheduledRun | id/job ref, schedule, slot, idempotency key, start/end, status, counts, error, checkpoint, quota |
| UniverseGroup | id, type, name, provider/source, membership version; relacja instrumentów, as-of |
| SelectorConfig | id, version, groups, weights, hard filters, budget, rotation |
| SelectionRun / SelectionCandidate | run ref, instrument, score/components, freshness, reason, selected, rank, snapshot refs |
| ScanProfile | id, version, name, filters, detector refs, timeframes, technical weights |
| ScanRun / ScanCandidate | run/job, profile version, candidate, status, score/components, signal refs, reason |
| PluginConfiguration | detector key, version, validated parameters, enabled, intervals |
| TechnicalSignal | stable occurrence key, instrument/series/timeframe, algorithm version, config, anchor refs, state, score, provenance |
| SignalEvent | occurrence, event/version, detected/confirmed/invalidated, asOf, evidence, unique event fingerprint |
| AutomaticWatchlistEntry / Event | instrument, active, entered, lastSelected, score/ref, expires, rejectUntil, reason, change timestamp |
Reuse existing Instrument, MarketSeries/Bar, Analysis/Snapshot, Job, Watchlist, Settings entities; reconcile naming/constraints. Unique keys on run/idempotency and occurrence+event fingerprint, FK consistency, indexes series/time, run/status, instrument/timeframe/type/asOf, membership and active rank. Transactionally store run outcomes and events. Retention 30d for operational runs/logs and temporary candidates; preserve referenced evidence/configs/versions, signals and saved analyses via durable refs (cleanup never deletes referenced inputs). Do not delete history on removal from watchlist.
## 5. REST proposals (existing /api/v1 conventions, names not binding)
| Method/path | Purpose |
|---|---|
| GET /schedules; PATCH /schedules/{id}; PATCH /automation | persisted schedule and global enable state |
| POST /schedules/{id}/runs; GET /jobs/{id}; GET /scheduled-runs | manual async, status, paginated history |
| GET /universe/groups; POST /universe/groups; PATCH /universe/groups/{id} | catalogue and custom membership |
| GET/PATCH /universe/config; POST /universe/runs; GET /universe/runs/{id}/candidates | config and selection with reasons |
| GET/POST /scan-profiles; PATCH/DELETE /scan-profiles/{id} | owned profiles; new version on edit, soft-delete if referenced |
| POST /scans; GET /scans; GET /scans/{id}/candidates | launch on locally available data, paginated sorted/filter results |
| GET /patterns; GET /patterns/{id}/events; POST /pattern-runs | terminal filters/history/as-of and manual local detekcja |
| GET/PATCH /detectors/{key}/configuration | versioned typed parameters |
| GET /watchlists/automatic; POST /scan-candidates/{id}/promote; POST /scan-candidates/{id}/reject | promotion idempotent and timed rejection |
Use established authorization and Problem Details. POST async 202 + jobId/status link; idempotency key and payload conflict 409; invalid filters or param constraints 400/422 using existing convention. No secret edit. PATCH uses expectedVersion/ETag, conflict on stale versions. Query range, limit/cursor, stable ordering score desc/instrument UUID; supported sort/filter allowlist. Evidence fields: instrumentId, series identity, interval, asOf, freshness, anchor time/price, state, direction, geometry, confirm/invalidate, quality components, detectorVersion, configVersion, evidenceRevisionRefs; unavailable vs no detection. Candidates report both scores, factors, exclusions, config version. Job history time and actual counts/requests/backoff. Do not expose credentials. Validate caps, dates, numeric finiteness. New Kafka messages only if existing registry/outbox insufficient; candidate events scan.requested/completed and technical.signal.detected, schema version, partition instrument/series or run, consumer idempotency, trace; not mandatory new topics.
## 6. Failure behavior
Budget and rate-limit governor per provider/feed, reserve capacity for manual watchlist, fair per-group scheduling. Requests deduplicated and grouped by compatible venue/feed, retry provider 429/5xx transient; permanent invalid symbol unsupported, no infinite retries. Stale data excluded from scores, show status and last time. Do not substitute feed silently. Partial runs cannot evict previously valid candidates solely because a provider failed: freeze that segment and mark stale/ineligible until successful refresh; expired/invalidated can be removed based on persisted evidence. A failed cycle does not falsely advance checkpoints.
