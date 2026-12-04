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


## Aktualizacja architektoniczna
UI wyłącznie REST API. Bez WebSocket/SSE i bez bezpośredniego dostępu do Kafka, DB, LLM. Polling statusów z REST; odświeżanie notowań co 5 min. Globalne akcje: wyszukiwanie GET /instruments?q=; wybór wyniku prowadzi do terminala; nowa analiza otwiera UI-08; alerty GET /alerts i nawigacja do celu; Paper/Real zmienia kontekst zapytań; zwiń menu lokalnie. Ukryj lub zablokuj funkcje jeszcze niedostępne w danym etapie, z etykietą etapu.
