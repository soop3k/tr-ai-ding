# MVP-3 — Automatyzacja i skaner

**Status: propozycja do interaktywnego zatwierdzenia.**

## Zakres
Python scheduler, nocny import, pięciominutowy cykl, deterministyczne pluginy, selekcja z akceptacją.

## Definition of Done
Automatyczne cykle bez przeglądarki, brak dublowania zadań, kandydat zatwierdzony do watchlisty z limitem 20.

Każdy etap: uruchomienie z Docker Compose, migracje, test integracyjny REST, test ścieżki Kafka gdy dotyczy, logi i trace, test ręczny UI, dokumentacja konfiguracji.

## Poza zakresem
Funkcjonalności późniejszych etapów. Brak backtestingu, CFD, automatycznej realizacji rzeczywistych zleceń.


## Market-data dependency
Scheduler and screening cycles use MVP-1 capability routing, grouped REST acquisition, request deduplication, checkpoints, calendars and provider quotas. WebSocket is optional and not a prerequisite.

## Rozszerzenie zakresu — wykrywanie formacji (zaakceptowane produktowo 2026-12-16)
MVP-3 obejmuje deterministyczny [Pattern Detection Engine](PATTERN_DETECTION.md), zintegrowany z pluginami sygnałów, skanerem i terminalem MVP-2. Formacje cenowe, świecowe, struktura rynku, dywergencje i zdarzenia techniczne wykrywane w Pythonie, bez LLM. Konfigurowalne detektory, dowody, historia, poziomy potwierdzenia/unieważnienia oraz warstwy wykresów. Zakres rozszerzenia zaakceptowany; algorytmy, progi, kontrakty i kolejność dostawy do warsztatu MVP-3. Nie jest to zgoda na implementację. Rekomendacje i strategie pozostają MVP-4; nie zmieniać zakresu MVP-2.

Dodatkowy DoD: rzeczywiste wykryte formacje z danych OHLCV, powtarzalność, brak lookahead, idempotencja w cyklach, wizualizacja dowodów, historia i konfiguracja, testy pozytywne/negatywne i graniczne dla każdego detektora.
