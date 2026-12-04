# UI-01 — Pulpit główny
Cel: centrum operacyjne, priorytet sygnałów i sytuacji wymagających reakcji. Siatka 12 kolumn: alerty, 4 KPI (wartość portfela, P&L dziś, otwarte pozycje, nowe sygnały), wykres kapitału i kalendarz, tabela rekomendacji i otwarte pozycje, briefing AI i status systemu. Kalendarz pokazuje symbole pozycji i rekomendacji oraz ikony wpływu. Wykres 1D/1T/1M, waluta PLN i instrumentu gdzie zasadne; benchmark opcjonalny. Filtry BUY/SHORT/WAIT, priorytet→ocena, szybki podgląd rekomendacji. Stan braku pozycji nie ukrywa nowych okazji. Alerty o EXIT, upływie czasu, nieważnej rekomendacji, nieaktualnych danych; kliknięcie prowadzi do celu.

### UI-02 · Sytuacja rynkowa
KPI: zagrożone pozycje, wspierane pozycje, rekomendacje do weryfikacji. Briefing AI, lista skutków dla pozycji (kierunek, ikona, HOLD/REVIEW/EXIT, uzasadnienie) i zmian rekomendacji (poprzednia→aktualna). Priorytet najpilniejszych zmian. Indeksy, VIX, mapa sektorów, szerokość rynku wyłącznie jako rozwijany kontekst; nie jest to struktura portfela. Kliknięcie symbolu prowadzi do terminala, pozycji lub rekomendacji stosownie do kontekstu.

### UI-03 · Skaner spółek
KPI: przeskanowane, spełniające kryteria, kandydaci, zatwierdzone; ostatnie/następne skanowanie. Tabela: symbol, sektor, cena, zmiana, RVOL, ATR%, momentum/trend, strategia, ocena, wpływ, status. Filtry po symbolu/sektorze, wolumenie, zmienności, strategii, kierunku i ocenie; sortowanie, zaznaczenie wielu. Akcje zatwierdź (dodanie do automatycznej watchlisty z limitem 20), odrzuć, przejdź do analizy. Kandydat nie jest rekomendacją. Pokaż przyczyny kwalifikacji i odrzucenia; nie usuwaj istniejących pozycji przy osiągnięciu limitu. Skan na żądanie z widocznym statusem, w produkcji zadanie backendowe.

### UI-04 · Obserwowane
Zakładki wszystkie / automatyczne / ręczne, licznik 20 dla automatycznych. Tabela: symbol, źródło selekcji, cena, zmiana, strategia, ostatni sygnał, ocena, wpływ, monitoring, ostatnia analiza. Ręczne dodanie instrumentu (wyszukiwarka), usunięcie, konfiguracja full/technical/off, uruchom analizę, przejście do terminala. Domyślne pełne monitorowanie ręcznych i zatwierdzonych spółek. Usunięcie z watchlisty nie wyłącza monitoringu otwartej pozycji. Odróżnij brak analizy od WAIT i nieaktualnych danych.

### UI-05 · Terminal analityczny
Układ: watchlista po lewej (~15%), dwa wykresy w centralnym obszarze (~55%), panel AI (~30%); na dole zakładki sygnały, wpływ informacji, agenci, historia, podobne przypadki. Dwa interwały, np. 5m i 1h; wybór interwału, zakresu i warstw (świece, wolumen, EMA, wsparcie/opór, formacje, wejście/SL/TP). Warstwy domyślnie istotne dla rekomendacji. Wykresy zsynchronizowane w czasie tam, gdzie ma to sens; nie pokazuj przyszłych świec w snapshocie. Panel BUY/SHORT/WAIT/AVOID, ocena, strategia, horyzont, poziomy, R/R, dowody za/przeciw, wpływ makro/mikro, podobne przypadki z wynikiem i różnicami liczbowymi. Ręczna pełna analiza przez UI-08, dodaj do watchlisty, szczegóły rekomendacji. Status i świeżość danych. LLM nie wylicza wskaźników z obrazu wykresu.

### UI-06 · Rekomendacje AI
Zakładki aktywne, oczekujące, monitorowane, historia/odrzucone; filtry instrumentu, kierunku, strategii, statusu, okresu, wpływu i ryzyka. Tabela: symbol, wersja strategii, kierunek, ocena, wejście, SL, TP, R/R, horyzont, ważność, status, wpływ, Paper/Shadow. Sortowanie priorytet działania→ocena, niezależne scenariusze jednej spółki. Zaznacz 2–3 i porównaj parametry, dowody, wyniki historyczne, wspólne ryzyka; brak możliwości uznania nieważnej rekomendacji za gotową. Statystyki dzień/tydzień/miesiąc oddzielnie Paper i Shadow. WAIT/AVOID zachowane. Score nie jest prawdopodobieństwem, formuła punktacji wymaga walidacji na etapie implementacji.

### UI-07 · Szczegóły rekomendacji
Nagłówek symbol, kierunek, ocena, status, wersja, ważność. Dwa wykresy: snapshot decyzji oraz przełącznik live. Panel wejście/strefa, SL, TP, ilość, modelowe ryzyko, R/R, horyzont, warunki unieważnienia. Dowody za/przeciw/niepewne, źródła, raporty agentów, historyczne przypadki (z wynikami i liczebnością), wynik niezależnych kontroli strategii i portfela. Monitoring Paper i Shadow osobno; rejestracja rzeczywistej transakcji po wykonaniu u brokera. Historia wersji tylko do odczytu; nowa analiza tworzy wersję, nie nadpisuje przeszłości. Raport post-trade po zakończeniu. Brak SL/TP blokuje gotowość scenariusza BUY/SHORT.

### UI-08 · Konfiguracja analizy
Formularz z instrumentem, zakresem historii, interwałem głównym i potwierdzającym, horyzontem, trybem (pełny domyślnie/techniczny), wyborem pluginów i strategii, kontekstem rynku, RAG, parametrami i podglądem kosztu gdy dostępny. Presety intraday/swing oraz domyślne ustawienia strategii. Walidacja interwałów, dat i wymaganych pluginów. Uruchomienie tworzy zadanie; pokaż postęp, błąd lub wynik i odnośnik do terminala/monitoringu. Nie generuj fikcyjnej rekomendacji przy braku danych.

### UI-09 · Portfel
Przełącznik Paper/Real globalny; KPI wartość, dzienny P&L, wolna gotówka, liczba otwartych pozycji. Alerty pilne, następnie tabela pozycji (domyślnie) lub kafelki: kierunek, cena wejścia i bieżąca, SL/TP, ilość, P&L netto, status ochrony, aktualna decyzja AI, czas do wyjścia, wpływ. Filtry wszystkie/uwaga/zysk/strata. Kafelki mają skalę SL→wejście→TP (dla SHORT odwrócona oś ryzyka). Wykres kapitału i kalendarz wpływu. Bez wykresu struktury portfela. Rejestruj faktyczne wejście Real, historię, wpłaty/wypłaty; nie nadpisuj kapitału istniejącej symulacji. Aktualizacja 5 min; przy opóźnieniu oznacz wycenę. SL/TP brokera nie zależą od aplikacji, ale zwykły SL nie gwarantuje maksymalnej straty.

### UI-10 · Szczegóły pozycji
Dwa wykresy live/snapshot z faktycznym wejściem, aktywnymi SL/TP, znacznikami zmian i wyjść. Panel bieżącej ceny, ilości, P&L, R, ryzyka początkowego, czasu i statusu ochrony (potwierdzony ręcznie/niepotwierdzony). Rekomendacja utrzymania HOLD/EXIT/REDUCE/ADJUST_SL/ADJUST_TP/REVIEW/UNKNOWN z uzasadnieniem i ważnością. Zakładki monitoring, wydarzenia, pierwotna rekomendacja, historia zmian. Ponowna ocena, rejestracja zmiany parametrów, częściowe/pełne wyjście. Dla Real zmiana SL/TP wymaga faktycznej zmiany u brokera i potwierdzenia, sygnał wyjścia nie oznacza zamknięcia. Dla Paper tylko wcześniej zwalidowane reguły. Pięciominutowe OHLC: przy nieznanej kolejności SL/TP konserwatywnie SL, luka wg dostępnego wykonania; nie zakładaj idealnej ceny. Stale/unknown jawnie.

### UI-11 · Kalendarz ekonomiczny
Domyślnie istotne dla pozycji lub rekomendacji, przełączniki Pozycje/Rekomendacje/Wszystkie, dziś/jutro/tydzień/zakres, typ, kraj, istotność, szukaj symbolu. Tabela czas, wydarzenie, poprzedni/prognoza/wynik (gdy dostępne), ikony wpływu na pozycje i rekomendacje. Kliknięcie rozwija źródło, ocenę przed/po publikacji, ważność strategii, działania, SL/TP bez automatycznych zmian. Nieznany kierunek przed publikacją to nie brak wpływu. Zdarzenie może wywołać ponowną analizę poza cyklem 5 min.

### UI-12 · Wpływ informacji
Lista po lewej, szczegóły po prawej (na małym ekranie rozwijane). Priorytet skutków, nie chronologia. Domyślnie istotne dla aktywnych decyzji; filtry po pozycji/rekomendacji, symbolu, kategorii i wpływie, opcjonalnie wszystkie. Każdy wiersz: nagłówek, czas, źródło, powiązane symbole i ikony; szczegóły: podsumowanie, dowody, odrębne oceny per pozycja/scenariusz, wpływ na SL/TP, ważność, proponowane działanie, link do oryginału. Kategorie makro, spółki, branże, osoby, ratingi, regulacje. Bez zdjęć, bookmarków i odczytanych newsów. Sentyment ceny nie jest wpływem na SHORT.

### UI-13 · Pamięć AI
KPI przypadki, ocenione, użyte dziś, ostatni zapis. Domyślnie aktualne wykorzystanie w decyzjach; zakładki sytuacje historyczne, post-trade, wyszukiwanie. Zapytanie naturalne i filtry strategii, symbolu, horyzontu, wyniku, typu pamięci. Lista podobieństwa, wyniku, daty i źródła; szczegóły dlaczego podobny, różnice i wpływ na aktualną rekomendację. Porównanie dwóch wykresów, znormalizowane ceny opcjonalnie, cechy RVOL/ATR/RSI/trend/makro. Pokaż zarówno przypadki zyskowne jak i stratne, liczebność, niepełną historię. Podobieństwo nie jest prawdopodobieństwem. Raporty post-trade w osobnej kolekcji, bez informacji z przyszłości w snapshotach wejścia. Wnioski to hipotezy, nie automatyczna zmiana strategii.

### UI-14 · Backtesting (po MVP)
Wyłącznie ekran z ikoną laboratorium, tytułem i tekstem „Po MVP — funkcjonalność przewidziana w kolejnej wersji”. Brak przycisku uruchamiania, konfiguracji, danych wynikowych i implementacji silnika.

### UI-15 · Skuteczność strategii
Źródła Paper/Real/Shadow, okres dzień/tydzień/miesiąc. KPI łączny P&L netto (Paper/Real), liczba zakończonych transakcji, strategie; Shadow: średni R, liczba scenariuszy, bez fikcyjnego kapitału. Wykres wyników wg strategii, ranking domyślnie P&L dla portfeli, średni R dla Shadow, sortowanie po liczbie transakcji; dodatkowo win rate/PF gdy dostępne i liczebność próby. Kliknięcie prowadzi do filtrowanej historii lub wyników scenariuszy. Brak danych oznacz jawnie. Brak backtestów, A/B/C/D, optymalizacji i automatycznego drift engine w MVP.

### UI-16 · Monitoring agentów
KPI analizowane, zakończone, błędy, koszt dziś. Cykl 5 min i postęp, procesy wg symbolu i celu (nowa rekomendacja, review pozycji, post-trade). Filtry statusów, wybór procesu, etapy dane→technika→kontekst→RAG→critic→synteza→risk. Szczegóły raportu, dowody, model, czas, tokeny, koszt, konsekwencje awarii. Ponów nieudane zadanie (idempotentnie, zachowaj historię). Koszty i limit budżetu; brak LLM nie zatrzymuje deterministycznych obliczeń i symulacji ochronnych. Ograniczony wynik nie jest pełną rekomendacją.

### UI-17 · Ustawienia
Zakładki Analiza, Strategie, Ryzyko, Paper Trading, AI i pamięć, Powiadomienia, Interfejs. Globalne ustawienia, bez profili. Domyślne: 5 min, watchlista auto 20, approval, full, RAG; katalog strategii z włączaniem i parametrami (wersjonowanie, brak zmiany istniejących pozycji); SL/TP obowiązkowe, oddalanie SL automatycznie wyłączone, limity ryzyka konfigurowalne. Paper 10 000 PLN, zwalidowane wyjścia, model kosztów; nie resetuj historii. AI: model, embedding, budżet, top K, wyraźne ostrzeżenie o reindeksacji. Alerty decyzji, zmian, danych, limitu; brak powiadomień bez istotnego wpływu. Interfejs dark/PL/fixed, compact, tabela domyślna. Zapis/odrzuć, walidacja, ostrzeżenie o niezapisanych zmianach. Limity początkowe do walidacji: 0,5% ryzyka transakcji, 3% łącznie, 2% dzienna strata, 20% na instrument, 35% na sektor (backend bez panelu struktury), 10 pozycji, R/R 2, bez dźwigni; budżet AI 5 USD/dzień i top K 20 to propozycje, nie optymalne ustawienia.

### UI-18 · Historia transakcji
Paper/Real, daty, symbol, strategia, kierunek, wynik, powód wyjścia, rekomendacja. KPI netto, liczba, win rate, koszty, opcjonalnie PF. Tabela wykonania: wejście/wyjście i czas, ilość, P&L brutto/netto, koszty, R, horyzont, powód, link do rekomendacji i raportu. Raport porównuje plan z wykonaniem, wykres wejścia/wyjścia, MAE/MFE, koszty i wnioski. Porównanie Paper/Real/Shadow dla tej samej wersji; brak któregoś wyniku jawny. Wynik oblicza Python, nie LLM. Częściowe wykonania zachowane, brak podwójnego zliczania.

### UI-19 · Źródła danych
KPI dostępne, opóźnione, nieskonfigurowane. Tabela źródło, rodzaj, rola primary/fallback/additional, status, czas danych, aktywność. Typy OHLCV, makro, wiadomości, FX, ratingi; opcjonalny status LLM i pgvector. Szczegóły konsekwencji dla decyzji; test połączenia, konfiguracja dostawcy, klucz API maskowany, historyczne nocne pobieranie i intraday, zapasowy dostawca. Ostrzeżenie przed wyłączeniem krytycznego źródła; przy braku notowań blokuj nowe Paper wejścia, nie fikcyjne ceny. Nie pokazuj tajnych kluczy w logach. Dostawcy i ceny/licencje do wyboru przed implementacją.

**Pierwszy etap: MVP-2.** Docelowy UX zatwierdzony; szczegóły implementacji i kontrakty do zatwierdzenia w etapie.

## Układ, dane i funkcje


## Akcje i nawigacja
| Akcja / kontrolka | Interfejs (propozycja) | Zachowanie |
|---|---|---|
| Odśwież | GET /dashboard | Pobierz aktualny snapshot bez uruchamiania analizy |
| Nowa analiza | NAV /analysis/new | Otwórz formularz |
| KPI portfela | NAV /portfolio | Przejdź do wybranego trybu |
| Wiersz rekomendacji | NAV /recommendations/:id | Szczegóły |
| Wiersz pozycji | NAV /portfolio/:id | Szczegóły |
| Alert | NAV cel alertu | Pokaż powiązany obiekt |
| Oznacz alert | PATCH /alerts/:id | Zapisz odczyt, nie rozwiązanie |
| Wszystkie wydarzenia | NAV /calendar | Filtr istotne |
| Wszystkie rekomendacje | NAV /recommendations | Zachowaj kontekst |

NAV = nawigacja React; LOCAL = stan widoku; LINK = źródło zewnętrzne; pozostałe = REST /api/v1. Filtry, sortowanie, zakładki, okresy i warstwy wykresów nie zmieniają danych domenowych. Zmiany filtrów nie wywołują analiz.

## Stany i reguły akcji
- Loading, empty, error, stale i brak uprawnień; nie pokazuj fikcyjnego sukcesu.
- Akcje mutujące: walidacja, pending, blokada ponownego kliknięcia, potwierdzenie gdy destrukcyjne, błąd z możliwością retry, odświeżenie przez REST po sukcesie. Zadanie asynchroniczne: 202 + jobId, polling REST, status terminalny; nie oznaczaj jako wykonane przed wynikiem.
- Akcje zależne od późniejszego etapu są niewidoczne albo wyłączone z opisem. Wspólne reguły w UI_COMMON.md.

## Rozbudowa przyrostowa
MVP-3 status cyklu; MVP-4 rekomendacje; MVP-5 portfel, alerty, kalendarz i wpływ; MVP-6 statystyki pamięci.

## Odbiór
Każda powyższa akcja ma test happy path, błąd i stan niedostępności (jeśli dotyczy); nawigacja zachowuje kontekst; dane pochodzą z REST, nie z mocków na końcu etapu. Placeholder UI-14 nie wymaga API.

## Do doprecyzowania w warsztacie etapu
Dokładne payloady, walidacje pól, komunikaty i makiety stanów; nie są jeszcze zatwierdzonym kontraktem.
