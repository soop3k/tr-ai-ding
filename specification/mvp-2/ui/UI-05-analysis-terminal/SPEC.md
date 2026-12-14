# UI-05 — Terminal analityczny /analysis/:symbol
Tożsamość routingu musi rozróżniać venue/walutę; użyć UUID lub jednoznacznego resolve przy zachowaniu konwencji routingu. Układ watchlista ~15%, dwa pionowo ułożone wykresy ~55%, panel techniki i AI ~30%, zakładki Wskaźniki / Wyniki AI / Historia analiz / Dane źródłowe poniżej. Nagłówek symbol, nazwa, venue, waluta, cena zapisana, provider/feed/adjustment, aktualność, czas. Akcje oddzielne Odśwież dane, Analiza techniczna, Analiza AI, dodaj do watchlisty. Konfiguracja przez UI-08.

## Wykresy
Domyślnie 5m i 1h; obsługiwane 5m/15m/1h/1D wg capability. Świece OHLCV, zoom, pan, crosshair czas/OHLCV/wskaźniki, maksymalizacja, synchronizacja znacznika czasu w granicach wspólnego pokrycia. Pierwsze 500 świec per wykres, dalsze strony w przeszłość. Niezależne warstwy: EMA20/50, wsparcie/opór i wolumen domyślnie; SMA20/50, RSI, MACD, ATR, RVOL opcjonalnie. Średnie i S/R na cenie; wolumen, RSI, MACD w panelach, ATR/RVOL w panelu wartości, opcjonalne serie. Wartości obu interwałów w tabeli, z jawnym okresem i parametrami. Rozgrzewka Python niezależna od widoku. Lightweight Charts preferowane po sprawdzeniu licencji, paneli i React 19; nie pisać własnego silnika bez uzasadnienia.

## Aktualne / Snapshot
Aktualne = najnowsza zapisana porównywalna seria, nie live. Przy braku/stale pokaż import. Odczyt i zmiana warstw bez dostawcy/LLM; podgląd techniki może liczyć Python bez zapisu. Widoczność warstwy nie zmienia snapshotu. Snapshot otwiera dokładne zapisane świece, parametry i wyniki; brak danych po retencji jawny. Jeżeli historyczny drugi interwał nie ma powiązanego snapshotu, pokaż brak; nie łącz go z bieżącym. Nie dopisuj przyszłych świec. Historia paginowana, link do UI-16, źródła i dowody. Zapamiętać ostatni instrument, interwały i warstwy.

## Analiza
Technika na żądanie zapisuje wyniki dla wybranych interwałów; AI na żądanie wykorzystuje zgodny wynik głównego interwału. Brak modelu nie blokuje techniki; brak rekomendacji. Wyniki AI pokazują zapisane raporty i czas/zakres, nie interpretują samoczynnie zmian ceny. Zmiana ustawień nie nadpisuje starej analizy.

Odbiór: dwa wykresy z PostgreSQL, synchronizacja, warstwy, poprawne wartości i stabilność na granicy stron, snapshot bez lookahead, jawny brak danych i nieaktualny feed, bez automatycznych vendor/LLM. Cele terminal <2 s, zmiana interwału <1 s, załadowana warstwa <100 ms.

## Wspólne wymagania
Zob. ../../UI_DESIGN.md i ../../DECISIONS.md. Rzeczywiste REST, stany loading/empty/error/stale, brak fikcyjnych wartości, dostępność klawiaturą. Zachować nawigację, kontekst i istniejące ekrany MVP-1. Nie aktywować funkcji przyszłych etapów.
