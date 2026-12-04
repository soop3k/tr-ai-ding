# MVP-6 — Pamięć i ewaluacja

**Status: propozycja do interaktywnego zatwierdzenia.**

## Zakres
pgvector, embeddingi snapshotów, wyszukiwanie i porównanie, Post-Trade, wyniki strategii, pełna ewaluacja Shadow.

## Definition of Done
Zakończony scenariusz→wynik Python→raport AI→indeks; następna analiza pobiera podobne przypadki bez wycieku przyszłości; ranking oddzielny dla Paper/Real/Shadow.

Każdy etap: uruchomienie z Docker Compose, migracje, test integracyjny REST, test ścieżki Kafka gdy dotyczy, logi i trace, test ręczny UI, dokumentacja konfiguracji.

## Poza zakresem
Funkcjonalności późniejszych etapów. Brak backtestingu, CFD, automatycznej realizacji rzeczywistych zleceń.
