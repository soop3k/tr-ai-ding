# Model danych MVP-2 — projekt
Wykorzystać istniejące Instrument, ProviderMapping, Candle, AnalysisSnapshot, AnalysisRun, TechnicalAnalysisResult, AIAnalysisRun, InputSnapshot, AgentEffect, ReportEffect, Job i usage. Nie powielać cen ani snapshotów. Nie zmieniać ich historycznych hashy i semantyki. Migracje rozszerzające, nie destrukcyjne.

| Encja logiczna | Minimalne pola i reguły |
|---|---|
| WatchlistEntry | ID, FK instrument, monitor_mode FULL/TECHNICAL/OFF, created_at, updated_at; unique instrument dla jednego użytkownika, usunięcie wpisu nie instrumentu |
| AnalysisConfiguration | Domyślna konfiguracja/preset: nazwa/identyfikator, main/confirmation interval, zakresy, zestaw wskaźników i parametry, tryb, wersja; nie wymaga dowolnych nazwanych szablonów |
| AppSetting | Trwałe preferencje analizy i UI, ostatni instrument, niezależne warstwy obu wykresów, wersja/updated_at; whitelist, walidacja, brak sekretów |

Fizyczne tabele można skonsolidować, jeśli zachowują semantykę. Wbudowane presety mogą być kodem/konfiguracją. Nie tworzyć osobnej tabeli dashboardu. Powiązanie dwóch zapisanych wyników technicznych tylko gdy potrzebne do odtworzenia kontekstu terminala; użyć referencji do istniejących snapshotów, nie kopii. Konkretny mechanizm grupowania i identyfikator historii ustalić w OpenSpec, z zachowaniem kompatybilności starego API. Brak powiązania jawny.

Indeksy: zweryfikować istniejące dla tożsamości i czasu Candle oraz Instrument i AnalysisRun; dodać tylko uzasadnione planem zapytania. Paginacja stabilna (czas + ID przy remisach). Ceny Decimal, UTC w zapisie, strefa giełdy w prezentacji, provenance i dokładne wartości w zapisanych wynikach. Zachować dotychczasową retencję i ochronę danych źródłowych.
