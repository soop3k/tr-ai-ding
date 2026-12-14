# Wspólny projekt UI MVP-2
Status: zasady zatwierdzone; makiety wymagają odbioru wizualnego.
Źródła: [UI_COMMON](../UI_COMMON.md), [oryginalny prototyp HTML](../reference/traiding_prototype.html). Używać jego stylistyki, nie kopiować funkcji późniejszych etapów.
Dark Navy: background #0B1019, surface #111925, hover #1A2433, border #253040, text #E6EDF7, muted #8796AA, primary #5D8EFF, positive #32C99A, negative #F57884, warning #E4B85D, AI #A78BFA. Logo tr[A]d[I]ng z fioletowymi nawiasami. Inter/system sans, liczby tabularne, 11–12 px meta, 13–14 px dane, 16 px panele, 24–26 px KPI, wiersz ok. 36 px, odstępy 4/8/12/16/24, radius 4–8. Desktop 1920×1080, min 1280×720. Nagłówek ok. 48 px, menu 208 px zwijane do 56, footer ok. 24 px, stały layout, lokalny scroll. Bez tickera, bez nowych profili. Globalne wyszukiwanie i nowa analiza; menu aktywne Pulpit, Obserwowane, Terminal, Monitoring agentów, Źródła danych, Ustawienia, Stan systemu; pozostałe ukryte/disabled wg istniejącego UX. Nie aktywować Paper/Real przed MVP-5.

## Makiety strukturalne
Każdy ekran ma wspólny header/sidebar/footer. Poniżej obszar główny.
~~~text
UI-01 Pulpit                                  [+ Nowa analiza]
[Obserwowane] [Analizy dziś] [Nieaktualne] [Koszt AI]
[Obserwowane instrumenty ~ 8/12] [Ostatnie analizy ~ 4/12]
[Aktywne zadania           ]    [Błędy i ostrzeżenia    ]

UI-04 Obserwowane                  [Odśwież] [+ Dodaj instrument]
[Szukaj lokalnie] [Giełda] [Status] [Szukaj u dostawcy]
[Symbol | Nazwa | Giełda | Waluta | Cena | Zmiana | RSI | RVOL |
 Aktualność | Ostatnia analiza | Monitoring | Akcje]
[Paginacja]

UI-05 NVDA | venue, feed, waluta, czas, aktualność
[Aktualne / Snapshot] [Odśwież dane] [Techniczna] [AI]
[Watchlista] [Wykres główny 5m, warstwy, max] [Technika 5m/1h]
[   15%    ] [Wykres potwierdzający 1h     ] [Raport AI ~30%]
[Wskaźniki | Wyniki AI | Historia analiz | Dane źródłowe]

UI-08 Konfiguracja analizy
[Instrument / preset / tryb] [Wskaźniki + parametry]
[Główny: interval / historia] [AI opcjonalne, główny interval]
[Potwierdzający: interval / historia] [Limit/cena gdy znane]
[Anuluj] [Uruchom]

UI-17 Ustawienia
[Analiza | AI | Interfejs]
[Domyślna konfiguracja] [Warstwy główne / potwierdzające]
[AI: istniejące limity do odczytu]
[Odrzuć] [Zapisz]
~~~
Makiety są opisem układu, nie implementacją. Nie traktować przykładowych cen, dat, kosztów, statusów lub procentów jako danych. Procent postępu tylko jeśli wiarygodny backend; brak rekomendacji i portfela. Dostępność klawiaturą, focus, etykiety, tekst statusu poza kolorem, stany loading/empty/error/stale/insufficient/expired. Zmiana filtrów nie tworzy analiz. Akcje pending, blokada duplikacji, odczyt po sukcesie, jawny błąd. Odbiór wizualny pięciu ekranów przed implementacją.
