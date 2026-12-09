# MVP-5 — Portfel i wpływ

**Status: propozycja do interaktywnego zatwierdzenia.**

## Zakres
Paper i Real, wykonania, monitoring 5 min, wydarzenia i newsy Impact First, historia.

## Definition of Done
Paper wejście i wyjście na świecach; Real ręczny zapis, częściowe wyjście, historia, alerty oraz aktualizacja oceny wpływu.

Każdy etap: uruchomienie z Docker Compose, migracje, test integracyjny REST, test ścieżki Kafka gdy dotyczy, logi i trace, test ręczny UI, dokumentacja konfiguracji.

## Poza zakresem
Funkcjonalności późniejszych etapów. Brak backtestingu, CFD, automatycznej realizacji rzeczywistych zleceń.


## Market-data dependency
Portfolio and impact views consume quotes/news only with explicit source, feed, freshness and stale/unknown states. Alpaca market-data access is not brokerage access; paper/real execution remains governed by this MVP and never by the market-data adapter.
