# MVP-2 — Dane i podstawowy UI

**Status: propozycja do interaktywnego zatwierdzenia.**

## Zakres
Pulpit, terminal z wykresami, ręczna watchlista, konfiguracja analizy, podstawowe ustawienia.

## Definition of Done
Wyświetlanie danych z PostgreSQL przez REST; ręczne dodanie instrumentu, uruchomienie analizy i odczyt wyniku; brak fikcyjnych rekomendacji.

Każdy etap: uruchomienie z Docker Compose, migracje, test integracyjny REST, test ścieżki Kafka gdy dotyczy, logi i trace, test ręczny UI, dokumentacja konfiguracji.

## Poza zakresem
Funkcjonalności późniejszych etapów. Brak backtestingu, CFD, automatycznej realizacji rzeczywistych zleceń.


## Market-data dependency
Charts and read-side views consume canonical candles/quotes with provider, feed, adjustment, freshness and quality provenance from MVP-1 routing. They must not assume Alpaca IEX equals SIP or that a fallback is semantically interchangeable.
