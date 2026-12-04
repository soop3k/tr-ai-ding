# MVP-1 — Integracje

**Status: propozycja do interaktywnego zatwierdzenia.**

## Zakres
Adapter jednego dostawcy danych, router LLM, CrewAI smoke workflow, ręczny import i analiza integracyjna.

## Definition of Done
Pobranie rzeczywistych danych instrumentu, zapis w DB, zadanie CrewAI z wynikiem i kosztem, retry i widoczne błędy.

Każdy etap: uruchomienie z Docker Compose, migracje, test integracyjny REST, test ścieżki Kafka gdy dotyczy, logi i trace, test ręczny UI, dokumentacja konfiguracji.

## Poza zakresem
Funkcjonalności późniejszych etapów. Brak backtestingu, CFD, automatycznej realizacji rzeczywistych zleceń.
