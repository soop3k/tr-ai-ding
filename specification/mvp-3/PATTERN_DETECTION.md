# MVP-3 — Pattern Detection Engine

Status: rozszerzenie zakresu produktowego zaakceptowane 16.12.2026. Szczegółowy projekt i parametry poniżej są podstawą warsztatu/OpenSpec, nie zgodą na implementację.

## Cel
Wykrywanie formacji i zdarzeń technicznych niezależnie od wskaźników liczbowych MVP-1. Korzystać z istniejących OHLCV, wskaźników i terminala MVP-2. Jeden deterministyczny rejestr pluginów Python, bez obowiązkowego AI i bez nowego serwisu. Ręczna analiza oraz cykl/screening MVP-3 używają tych samych detektorów.

## Katalog zakresu
| Grupa | Detektory |
|---|---|
| Formacje cenowe | Podwójne dno i szczyt; głowa i ramiona oraz odwrócona; trójkąty zwyżkujące, zniżkujące i symetryczne; flagi wzrostowe i spadkowe |
| Formacje świecowe | Doji, Hammer, Shooting Star, Bullish/Bearish Engulfing |
| Struktura rynku | HH, HL, LH, LL; kanały wzrostowe/spadkowe; linie trendu; konsolidacje |
| Poziomy | Strefy wsparcia/oporu, wybicie i retest |
| Momentum | Dywergencje RSI i MACD, przecięcia średnich |
| Wolumen i pullback | Wybicia wolumenowe/RVOL; pullback do EMA20/EMA50 |

Dokładne warianty, parametry i definicje matematyczne do warsztatu. Nie przypisywać formacjom gwarantowanych wyników ani prawdopodobieństw. Techniczny kierunek nie oznacza zlecenia.

## Kontrakt detektora — projekt
Wejście: uporządkowane zamknięte OHLCV, instrument UUID, venue, interwał, provider/feed/adjustment, zakres i czas as-of, wymagane serie wskaźników, wersjonowane parametry. Brak danych lub niezgodna seria daje jawny stan niedostępności, nie sygnał.
Wyjście: stabilna tożsamość wystąpienia, typ i wariant, kierunek techniczny (bullish/bearish/neutral), status, punkty kotwiczące (timestamp i cena), zakres formacji, poziom/warunek potwierdzenia i unieważnienia jeśli dotyczy, detectedAt/confirmedAt, dowody, parametry, wersja algorytmu, provenance, odniesienie do snapshotu/serii. Opcjonalna deterministyczna miara dopasowania nie jest prawdopodobieństwem zysku. Proponowane stany: forming, confirmed, invalidated, expired; niewystarczające dane i błąd oddzielnie od braku formacji. Nie wymuszać potwierdzenia lub poziomu cenowego dla detektorów, których semantyka go nie posiada.

## Zasady czasowe i niezawodność
- Brak lookahead: pivot wymagający kolejnych świec staje się dostępny dopiero po ich zamknięciu; czas kotwicy nie jest czasem wykrycia. Historyczne odtworzenie as-of nie może pokazywać późniejszych potwierdzeń.
- Algorytmy używają odpowiedniego warmup i historii niezależnie od paginacji wykresu. Nie mieszać feedów ani sztucznie uzupełniać luk.
- Ten sam input i wersja dają ten sam wynik; powtórny cykl/retry nie tworzy duplikatu. Nowe potwierdzenie lub unieważnienie zapisuje zdarzenie/wersję, zachowując historię i pierwotne dowody. Zmiana konfiguracji nie nadpisuje starej analizy.
- Wykorzystać istniejące obliczenia wskaźników, routing dostawców, Job Registry, kontrolę konkurencji i retry. Ograniczyć zakres przeliczeń i współdzielić wyniki między skanerem a analizą. Bez nowych wywołań LLM w detekcji.
- Konfigurowalne włączenie/wyłączenie pluginów, interwały i parametry (np. tolerancja pivotów, minimalna długość, odległość, próg RVOL); walidacja i wersjonowanie. Dokładne wartości domyślne nieuzgodnione.

## Integracja UI
UI-05: niezależna warstwa Formacje na obu wykresach, znaczniki świec i pivotów, linie trendu/szyi/kanałów, strefy i poziomy; możliwość wyboru konkretnej formacji z listy, jej podświetlenia i ukrycia warstwy. Zakładka Formacje i sygnały: typ, interwał, czas, stan, dowody, potwierdzenie/unieważnienie, historia. Aktualne dane i snapshot rozdzielone, brak późniejszych świec w historycznym widoku. Zachować Dark Navy i układ MVP-2.
UI-08/UI-17: wybór i konfiguracja pluginów, parametry i domyślne zestawy; zmiany nie uruchamiają AI ani nie zmieniają zapisanych wyników.
UI-03: kandydaci i filtry według wykrytych formacji, szczegóły przesłanek i link do terminala. Zatwierdzanie do automatycznej watchlisty z limitem 20 bez automatycznych transakcji.
UI-16: status wykonania detekcji i błędy rzeczywistego joba; Python bez kosztów LLM. Opcjonalna ręczna interpretacja AI może korzystać ze zwalidowanych dowodów, bez generowania rekomendacji MVP-4.

## Kryteria odbioru
1. Każdy uzgodniony detektor: pozytywne i negatywne fixture, przypadki graniczne, braki danych, jawne dowody i reprodukowalność.
2. Testy as-of i pivotów: brak przedwczesnego potwierdzenia, brak wycieku przyszłości, poprawne zmiany stanu.
3. Dwa identyczne cykle/retry bez duplikatów, zachowana historia zmian i wersji konfiguracji.
4. Realne dane z PostgreSQL, zgodny feed, dwa interwały; skaner pokazuje rzeczywiste wyniki, nie mocki; bez LLM w Python.
5. Terminal rysuje właściwe punkty i poziomy, filtry i warstwy działają, snapshot odtwarza stan historyczny.
6. Zapis konfiguracji, obsługa błędów, REST i wymagane testy integracyjne, UI/Playwright, brak regresji MVP-1/2; pomiar kosztu i czasu cyklu na VPS.
7. Brak BUY/SHORT/WAIT/AVOID, strategii, SL/TP transakcji, backtestingu, autozleceń i fikcyjnej skuteczności. MVP-4 może konsumować wyniki jako dowody.

Do dalszego warsztatu: dokładne algorytmy i tolerancje dla każdego detektora, wybór zakresów i interwałów skanowania, schemat trwałości/retencji, REST/Kafka, priorytet implementacji, wydajność i makiety. Nie rozpoczynać implementacji na podstawie samego rozszerzenia.
