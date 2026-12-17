# Rejestr decyzji warsztatu
| ID | Decyzja | Status |
|---|---|---|
|3.01|Backend scheduler niezależny od przeglądarki|Akceptowana|
|3.02|Istniejąca infrastruktura, workery, Job Registry, PostgreSQL, Kafka, outbox|Akceptowana|
|3.03|Kalendarz giełdy, święta, strefy, domyślnie bez odpytywania poza sesją|Akceptowana|
|3.04|Przyrostowa aktualizacja co 5 min, grupowanie, limity dostawcy|Akceptowana|
|3.05|Nocne uzupełnianie braków i korekt bez pełnego importu|Akceptowana|
|3.06|Ręczna i automatyczna watchlista oraz zbiór skanera|Akceptowana|
|3.07|Gotowe grupy oraz własne listy instrumentów|Akceptowana|
|3.08|Automatyczna lista z konfigurowalnym limitem domyślnie 20; ręczne przenoszenie na listę ręczną|Akceptowana|
|3.09|Detekcja i analiza automatyczna deterministyczna w Pythonie, bez LLM|Akceptowana|
|3.10|Domyślnie 5m i 1h, konfigurowalne interwały i detektory|Akceptowana|
|3.11|Brak duplikatów i nakładania tego samego zadania, retry, wznowienie|Akceptowana|
|3.12|Globalny przełącznik i niezależne harmonogramy|Akceptowana|
|3.13|Monitoring czasu, błędów, instrumentów i limitów API|Akceptowana|
|3.14|Ograniczona współbieżność, nowe zamknięte świece, brak zbędnych obliczeń|Akceptowana|
|3.15|Bez strategii, rekomendacji automatycznych, backtestingu i transakcji|Akceptowana|
|3.16|Wszystkie wymienione formacje cenowe, oba kierunki flag|Akceptowana|
|3.17|Doji, Hammer, Shooting Star, Bullish/Bearish Engulfing|Akceptowana|
|3.18|HH, HL, LH, LL, kanały trendu, linie trendu, konsolidacje|Akceptowana|
|3.19|Strefy wsparcia/oporu, wybicie, retest|Akceptowana|
|3.20|Dywergencje RSI/MACD, przecięcia średnich, pullbacki, anomalie wolumenowe|Akceptowana|
|3.21|Niezależne włączane/wyłączane pluginy Python|Akceptowana|
|3.22|Forming, confirmed, invalidated, expired zależnie od typu|Akceptowana|
|3.23|Jakość dopasowania 0–100, bez prawdopodobieństwa zysku|Akceptowana|
|3.24|Edytowalne tolerancje, liczba świec, progi i potwierdzanie|Akceptowana|
|3.25|Tylko zamknięte świece dostępne as-of|Akceptowana|
|3.26|Niezależne interwały i porównanie kierunków|Akceptowana|
|3.27|Warstwy formacji na obu wykresach|Akceptowana|
|3.28|Historia, zmiany stanu, parametry, dowody, wersje|Akceptowana|
|3.29|Ręczna detekcja z terminala|Akceptowana|
|3.30|Wspólny silnik dla skanera, schedulera i terminala|Akceptowana|
|3.31|Osobny ekran skanera, Dark Navy|Akceptowana|
|3.32|Profile Intraday, Swing, Breakout, Reversal, Custom|Akceptowana|
|3.33|Gotowe i własne profile|Akceptowana|
|3.34|Wszystkie filtry opcjonalne|Akceptowana|
|3.35|Kierunek techniczny|Akceptowana|
|3.36|Status formacji|Akceptowana|
|3.37|Technical Score 0–100 z konfigurowalnymi wagami|Akceptowana|
|3.38|Wyjaśnienie czynników rankingu|Akceptowana|
|3.39|Automatyczna aktualizacja listy po rankingu|Akceptowana|
|3.40|Konfigurowalny minimalny czas pobytu z uwzględnieniem ważności|Akceptowana|
|3.41|Czasowe odrzucanie kandydatów|Akceptowana|
|3.42|Historia skanowania i zmian listy|Akceptowana|
|3.43|Nieaktualne/brakujące dane jawne, bez rankingu|Akceptowana|
|3.44|Link do instrumentu, interwału i formacji w terminalu|Akceptowana|
|3.45|Ręczny skan PostgreSQL bez wymuszania dostawcy i LLM|Akceptowana|
|3.46|Universe Selector przed pełną analizą|Akceptowana|
|3.47|ATR%, RVOL, płynność, dynamika, przyspieszenie wolumenu|Akceptowana|
|3.48|Wagi domyślne edytowalne w ustawieniach zaawansowanych|Akceptowana|
|3.49|Limit skanowania domyślnie 200, ograniczany zasobami i dostawcą|Akceptowana|
|3.50|Selekcja domyślnie 15 min i skan 5 min|Akceptowana|
|3.51|Priorytet ręcznej watchlisty, niezależnie od selekcji|Akceptowana|
|3.52|Grupy spółek, indeksów i ETF według dostępności|Akceptowana|
|3.53|Konfigurowalne kryteria ceny, obrotu i dostępności według grupy|Akceptowana|
|3.54|Rotacja instrumentów spoza priorytetowej listy|Akceptowana|
|3.55|Lekka grupowa akwizycja przed pełną historią|Akceptowana|
|3.56|Universe Score i Technical Score niezależne, z wyjaśnieniem|Akceptowana|
|3.57|Przegląd rynku z rankingiem selekcji|Akceptowana|
|3.58|Siedem obszarów UI Dark Navy|Akceptowana|
|3.59|Wyjaśnienia wybrania, pominięcia, dodania, usunięcia|Akceptowana|
|3.60|Akceptacja finalnych makiet przed implementacją|Akceptowana|
|3.61|Moduły obecnego backendu bez zbędnych usług, workerów i topiców|Akceptowana|
|3.62|Minimalny model PostgreSQL bez duplikacji danych|Akceptowana|
|3.63|Mechanizmy i początkowe parametry detektorów|Akceptowana|
|3.64|Wspólne pivoty, wskaźniki i obliczenia|Akceptowana|
|3.65|Brak lookahead|Akceptowana|
|3.66|Niezmienność starych wyników po zmianie konfiguracji|Akceptowana|
|3.67|Wznowienie bez lawiny zaległych cykli|Akceptowana|
|3.68|Cele wydajnościowe na VPS|OTWARTE|
|3.69|Retencja operacyjna 30 dni domyślnie, zachowana historia formacji i dowodów|Akceptowana|
|3.70|Globalne limity, backoff, priorytet ręcznej listy|Akceptowana|
|3.71|Testy pozytywne, negatywne, graniczne, integracja i istniejące bramki|Akceptowana|
|3.72|Cztery przyrosty 3A–3D|Akceptowana|
|3.73|Codex bez obowiązkowego OMX i obowiązkowych subagentów|Akceptowana|
|3.74|Monitoring kosztów per przyrost bez sztywnego limitu kredytów|Akceptowana|
|3.75|Branch MVP-3, OpenSpec z zatwierdzonej specyfikacji, PR do main bez merge|Akceptowana|
