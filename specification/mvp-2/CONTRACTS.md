# Kontrakty MVP-2 — projekt do OpenSpec
Prefix /api/v1. Kanoniczne OpenAPI i generowany klient TS pozostają źródłem prawdy implementacyjnej. Poniższe nowe pola i ścieżki są propozycją, nie nakazem duplikowania istniejącego API.

| Metoda i ścieżka | Zastosowanie |
|---|---|
| GET /instruments | Nowy lokalny katalog; q, exchange, currency, type, limit/cursor; wyniki z UUID, tożsamością, dostępnymi zakresami i metadanymi |
| GET /instruments/search | Istniejące wyszukiwanie u dostawcy na żądanie |
| POST /instruments | Istniejąca rejestracja |
| GET /instruments/:id/candles | Istniejące; dostosować zakres, interval, route/feed/adjustment, limit domyślnie 500 dla wykresu, before/cursor, coverage, truncation i provenance; nie łamać klientów MVP-1 |
| GET /instruments/:id/quote | Istniejące, tylko jawne żądanie danych zewnętrznych |
| POST /imports | Istniejący job importu; ręczne przyrostowe odświeżenie |
| GET /imports/:id | Istniejący status |
| GET/POST /watchlist | Lista z lokalnym read-side i paginacją; dodanie instrumentId + monitorMode |
| PATCH/DELETE /watchlist/:id | Zmiana preferencji monitorowania / usunięcie wpisu |
| GET /dashboard | Agregaty z bazy: obserwowane, analizy dziś, nieaktualne dane, koszt AI, ostatnie analizy, aktywne joby, błędy |
| GET/PATCH /settings | Preferencje z walidacją i wersją, zapis/odrzuć |
| GET /analysis/configuration | Istniejące dostępne opcje i ograniczenia |
| POST /analysis/technical-runs | Istniejąca zapisywana technika; dla obu interwałów użyć kompatybilnego mechanizmu |
| POST /analysis/ai-runs | Istniejące AI z odpowiednim technicznym wynikiem |
| POST /analysis/runs | Istniejące Full; tylko świadomie wybrana akcja AI |
| GET /analysis/runs | Nowa paginowana historia per instrument, interwał, typ, status, czas |
| GET /analysis/runs/:id | Istniejące szczegóły |
| GET /analysis/runs/:id/snapshot | Istniejący niezmienny snapshot |
| GET /analysis/runs/:id/usage | Istniejące koszty |
| GET /llm/budget | Istniejący budżet do odczytu |
| GET /system/jobs/... | Istniejące monitorowanie, kroki, retry/cancel |

Odczyt techniki do wykresów: rozszerzenie read-side lub dedykowany ograniczony endpoint GET; projektant ma wybrać najmniejsze kompatybilne rozwiązanie. Parametry instrumentId, interval, route/series identity, range, indicator keys + parametry; odpowiedź timestamps, wartości/komponenty, units, algorithm versions, provenance, warmup/insufficient/truncated. Bez skutków ubocznych. Snapshot używa zapisanych danych i wartości, nie przelicza ich według aktualnej konfiguracji.

Lista i wykres: stabilne kursory, kolejność i limit, nextCursor/hasMore lub istniejący zgodny kontrakt. Null z przyczyną zamiast zera. Przedział czasu i granice inkluzywności udokumentować. Nie przedstawiać danych z różnych feedów jako jednej serii. Wartości dokładne zgodne z istniejącym API.

Mutacje: użyć istniejącej idempotencji, walidacji i Problem Details; duplicate watchlist nie tworzy drugiego wpisu (idempotentny sukces lub jawny konflikt); job 202 + identyfikator, rzeczywisty status terminalny; błędy 400/404/409/422/429/503 wg kontraktu, Retry-After jeśli znane. Nie tworzyć nowych topiców Kafka jeśli niepotrzebne. Schema/client parity i testy kontraktowe.
