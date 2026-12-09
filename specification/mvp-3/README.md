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
