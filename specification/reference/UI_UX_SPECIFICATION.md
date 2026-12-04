# tr[A]d[I]ng — UI/UX Specification

**Wersja 1.0 · 3 grudnia 2026 · MVP · język polski**

Dokument konsoliduje zatwierdzone projekty UI-01–UI-19. W razie sprzeczności z wcześniejszą specyfikacją funkcjonalną obowiązują najnowsze decyzje opisane tutaj w zakresie MVP. Prototyp `traiding_prototype.html` jest demonstracją UX, nie implementacją produkcyjną.

## 1. Cel i zasady produktu

tr[A]d[I]ng wspiera krótkoterminowe decyzje inwestycyjne, łącząc deterministyczną analizę techniczną Python, CrewAI i pamięć semantyczną. Interfejs prezentuje przede wszystkim konsekwencje informacji dla konkretnej pozycji, rekomendacji i strategii, a nie agregat wiadomości. Użytkownik wykonuje rzeczywiste transakcje ręcznie u brokera; aplikacja nie składa zleceń.

**Impact First:** informacja → ocena wpływu → weryfikacja strategii → propozycja działania. W każdym widoku najpierw pokazujemy pozycje i rekomendacje wymagające reakcji. Źródła i dowody są dostępne do weryfikacji. Ocena AI nie stanowi gwarancji wyniku ani prawdopodobieństwa sukcesu.

### Zatwierdzony zakres

- Hybrid: profesjonalny terminal + przejrzysty fintech AI; Dark Navy, compact, fixed layout, PL, desktop-first.
- Jeden użytkownik, brak profili i przełączania kont; uwierzytelnienie nadal wymagane przy wdrożeniu publicznym. Brak market ticker bar.
- Skaner proponuje spółki, użytkownik zatwierdza; maks. 20 automatycznie wybranych spółek na watchliście. Ręczne pozycje watchlisty poza tym limitem, domyślnie pełny monitoring. Brak automatycznego usuwania bez wyjaśnienia.
- Pełna analiza domyślnie, dwa wykresy (główny i wyższy interwał), tylko istotne warstwy; porównania historyczne zarówno semantyczne jak i liczbowe.
- Wiele scenariuszy na spółkę; ranking rekomendacji: priorytet działania, potem ocena; porównanie 2–3 scenariuszy; niezmienne wersje i snapshot + live.
- Paper Trading: wszystkie kwalifikujące się scenariusze po walidacji kapitału i ryzyka; kapitał początkowy 10 000 PLN; Shadow Signal Tracking niezależnie od kapitału, również dla odrzuconych przez AI poprawnych bazowych scenariuszy. Real: ręczna ewidencja wykonania. Oddzielne wyniki; automatyczny Post-Trade Report.
- Portfel domyślnie tabela, opcjonalne kafelki; bez struktury sektorowej portfela. Obowiązkowe SL i TP przy otwarciu pozycji i w rekomendacji; rzeczywiste zlecenia ochronne u brokera potwierdza użytkownik. Aplikacja nie weryfikuje ich automatycznie. Częściowe zamknięcie i opcjonalny trailing stop; automatyczne wyjście Paper wg zwalidowanych reguł. AI nie oddala SL samodzielnie.
- Aktualizacja notowań i techniki co 5 minut, bez streamingu ticków w MVP. CrewAI zdarzeniowo. Nocne pobieranie historii. Odliczanie czasu lokalne w UI, terminy niezależnie w backendzie.
- Kalendarz i informacje domyślnie istotne dla pozycji/rekomendacji; ikona i kolor wpływu. Brak zakładek zapisanych newsów i statusu przeczytania.
- Backtesting wyłącznie placeholder, bez konfiguracji, API i silnika. CFD/dźwignia po MVP. Skuteczność strategii wyłącznie z Paper/Real/Shadow.
- Pamięć AI: ręczne wyszukiwanie semantyczne, porównania wykresów. Monitoring kosztów i ponawianie zadań. Konfigurowalne strategie i zapasowi dostawcy danych.

## 2. Design system

| Token | Wartość | Użycie |
|---|---|---|
| background | #0B1019 | tło aplikacji |
| surface | #111925 | panele, menu |
| hover | #1A2433 | aktywność wiersza |
| border | #253040 | separatory |
| text | #E6EDF7 | tekst główny |
| muted | #8796AA | metadane |
| primary | #5D8EFF | akcje, wejście, aktywna nawigacja |
| positive | #32C99A | korzystny wpływ / zysk / TP |
| negative | #F57884 | niekorzystny wpływ / strata / SL |
| warning | #E4B85D | niepewność, pilność, brak aktualności |
| AI | #A78BFA | AI, pamięć, dowody |

Logo: `tr[A]d[I]ng`, fioletowe [A] i [I], pozostałe litery jasne. Inter lub systemowy sans-serif; liczby tabularne, JetBrains Mono opcjonalnie dla danych technicznych. Rozmiary 11–12 px metadane, 13–14 px dane, 16 px nagłówki paneli, 24–26 px KPI i tytuły. Odstępy 4/8/12/16/24 px, promienie 4–8 px. Bez zbędnych gradientów i zdjęć. Wysokość wiersza ~36 px. Kolor nie jest jedynym nośnikiem znaczenia: ikona, tekst statusu, tooltip oraz dostępna etykieta.

AppShell: nagłówek 48 px, menu 208 px (zwinięte 56 px), pasek stanu ~24 px, bez tickera. W nagłówku globalne wyszukiwanie instrumentu, Paper/Real, alerty, nowa analiza. Menu stałe, przewijany obszar treści; desktop 1280×720 minimum projektowe, preferowane 1920×1080. Mniejszy ekran: menu zwijane, panele układane pionowo, tabela przewijana lokalnie. Brak drag-and-drop layoutu. Focus widoczny, obsługa klawiaturą, Escape zamyka drawer/dialog, etykiety pól, kontrast, bez migania.

## 3. Architektura informacji

| ID | Ekran | Ścieżka | Dostęp |
|---|---|---|---|
| UI-01 | Pulpit | /dashboard | menu |
| UI-02 | Sytuacja rynkowa | /market | menu |
| UI-03 | Skaner spółek | /screener | menu |
| UI-04 | Obserwowane | /watchlist | menu |
| UI-05 | Terminal analityczny | /analysis/:symbol | menu / kontekst |
| UI-06 | Rekomendacje AI | /recommendations | menu |
| UI-07 | Szczegóły rekomendacji | /recommendations/:id | kontekst |
| UI-08 | Konfiguracja analizy | /analysis/new | nagłówek / kontekst |
| UI-09 | Portfel | /portfolio | menu |
| UI-10 | Szczegóły pozycji | /portfolio/:positionId | kontekst |
| UI-11 | Kalendarz | /calendar | menu |
| UI-12 | Wpływ informacji | /news | menu |
| UI-13 | Pamięć AI | /intelligence | menu |
| UI-14 | Backtesting | /backtesting | menu, placeholder |
| UI-15 | Skuteczność strategii | /strategies | menu |
| UI-16 | Monitoring agentów | /agents | menu |
| UI-17 | Ustawienia | /settings | menu |
| UI-18 | Historia transakcji | /portfolio/history | menu |
| UI-19 | Źródła danych | /settings/sources | menu |

Grupy menu: Centrum operacyjne (01,02,03,04); Analiza i AI (05,06,11,12); Inwestycje (09,18); Laboratorium (14,15,13); System (16,19,17). 16 pozycji menu, 3 ekrany kontekstowe. Backtesting widoczny z ikoną zegara i etykietą „Po MVP”.

## 4. Wspólne interakcje i stany

- Kliknięcie instrumentu otwiera terminal; rekomendacji → UI-07; pozycji → UI-10; źródła → oryginalny dowód; alertu → właściwy obiekt. Filtry kontekstowe przekazywane w nawigacji; powrót zachowuje filtr i pozycję scrolla.
- Panel boczny do szybkiego podglądu; pełny widok dla szczegółów. Wspólne komponenty InstrumentSearch, ImpactIcon, ImpactAssessment, PositionStatus, FreshnessLabel, DualChart, EvidencePanel, HistoricalCases, AlertCenter, PortfolioModeSwitcher, DataTable.
- Stany: loading (skeleton), brak danych (z działaniem naprawczym), brak dopasowań, błąd częściowy, błąd krytyczny, stale, offline, sesja zamknięta, analiza w kolejce/w toku. Brak wyniku nie oznacza zera. Brak oceny wpływu ≠ brak wpływu.
- Czas lokalny Europe/Warsaw z oznaczeniem CET/CEST oraz czas źródła. Ceny w walucie instrumentu, portfel w PLN domyślnie. Pokazuj aktualność FX. Nie mieszaj wyników Paper/Real/Shadow.
- Aktualizacja danych nie może przestawiać wierszy w trakcie wyboru/porównania; zachowaj selekcję. Zmiany statusu i alerty aktualizowane po zdarzeniu/pollingu. Brak tick streamingu.
- Akcje mutujące: walidacja, podgląd, potwierdzenie, wynik, możliwość ponowienia; nie oznaczaj sukcesu przy błędzie. Alert odczytany nie znaczy rozwiązany. Dane demonstracyjne zawsze oznaczone.

### Ikony wpływu (Impact First)

| Ikona | Kolor | Znaczenie |
|---|---|---|
| ↗ | zielony | potencjalnie korzystny dla konkretnego scenariusza |
| ↘ | czerwony | potencjalnie niekorzystny |
| ⚠ | żółty | niepewny / ryzyko zmienności |
| — | szary | oceniono brak istotnego wpływu |
| ? | szary | nie oceniono / brak danych |

W tabelach symbol + ikona i kolor; tooltip i kliknięcie prowadzą do oceny. Dla SHORT korzystny wpływ może oznaczać spadek ceny. Jeżeli spółka posiada kilka pozycji/scenariuszy, identyfikuj je osobno po rozwinięciu; nie agreguj sprzecznych ocen do zielonej ikony. Szczegóły: ważność strategii, wpływ, ryzyko osiągnięcia SL (ocena jakościowa), SL/TP aktualne i proponowane, działanie, dowody, czas i ważność oceny. Zmiana rekomendacji nie zmienia wykonanej transakcji ani zlecenia brokera.

## 5. User journeys

1. Poranek: Pulpit → sytuacja rynkowa / kalendarz → skaner → zatwierdź kandydatów → watchlista → terminal.
2. Sygnał automatyczny: analiza → walidacja → rekomendacja → szczegóły / porównanie → Paper automatycznie po spełnieniu warunków; Real ręcznie u brokera, następnie ewidencja z potwierdzeniem SL/TP.
3. Analiza ręczna: globalne wyszukiwanie → konfiguracja → wybór pluginów/interwałów/horyzontu → stan zadania → terminal → rekomendacja.
4. Monitoring: portfel → alert / wpływ → szczegóły pozycji → HOLD/REVIEW/EXIT/REDUCE/ADJUST_SL/ADJUST_TP/UNKNOWN → ręczne wykonanie i ewidencja Real lub zwalidowana reguła Paper.
5. Po sesji: historia → raport post-trade → porównanie Real/Paper/Shadow → skuteczność strategii → pamięć AI.
6. Problem systemu: alert → monitoring agentów lub źródła → konsekwencje dla decyzji → ponów zadanie / skonfiguruj źródło zapasowe.

## 6. Szczegółowa specyfikacja ekranów

### UI-01 · Pulpit główny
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

## 7. Kryteria akceptacji MVP

- Wszystkie 19 widoków dostępne, 18 funkcjonalnych i 1 placeholder; globalne menu, wyszukiwanie i kontekstowe przejścia.
- Polskie etykiety, spójne tokeny, brak tickera/profili/struktury portfela, obsługa klawiaturą i czytelność desktopowa.
- Skaner → zatwierdzenie → watchlista; limit 20 automatycznych, ręczne niezależne. Terminal → konfiguracja → wynik i monitorowanie.
- Dwa wykresy, snapshot/live, warstwy istotne; dowody, kontrargumenty, historyczne porównania, wersje rekomendacji.
- Rekomendacje z poprawnymi SL/TP i ryzykiem, porównanie 2–3; Paper/Real/Shadow oddzielne, ręczna ewidencja Real, status ochrony u brokera.
- Impact First konsekwentnie w pulpicie, rynku, kalendarzu, wiadomościach i szczegółach; rozróżnienie SHORT, niepewności i braku oceny.
- Pięciominutowe dane, stale i błędy widoczne; system działa niezależnie od przeglądarki. Post-trade i historia bez nadpisywania.
- Pamięć semantyczna, koszty, retry, konfiguracja strategii i źródeł; brak realnych kluczy w prototypie.
- Backtesting pozostaje placeholderem. Brak handlu automatycznego Real i CFD w MVP.

## 8. Granice prototypu i implementacja

HTML/CSS/JS offline, wspólny stan demonstracyjny, nawigacja hash, bez zewnętrznych bibliotek. Produkcja planowana w React/TypeScript z komponentami wielokrotnego użytku i backendem Python/CrewAI. Prototyp nie pobiera danych, nie wykonuje AI/RAG, nie wysyła zleceń, nie sprawdza SL u brokera; wykresy i wyniki są fikcyjne. Wyszukiwanie pamięci w demo jest tekstowe. Formularze i symulacje pokazują przepływy UI, nie zapewniają kompletnej walidacji finansowej. Stan lokalny resetuje się po przeładowaniu. Nie jest to dowód wdrożenia kryteriów akceptacji. W produkcji konieczne testy dostępności, integracji, danych point-in-time, wykonania i ryzyka.

## 9. Otwarte decyzje przed implementacją

Dostawcy danych i licencje, modele AI/embeddingi, definicje i parametry strategii, polityka świeżości per źródło, dokładny model kosztów/FX/wykonania, score i progi, kanały alertów, uwierzytelnienie, polityka budżetowa i backup. Nie blokują prototypu UI. Wcześniejsza szczegółowa architektura backendu nie jest częścią tego dokumentu.
