# MVP-4 — Rekomendacje

**Status: propozycja do interaktywnego zatwierdzenia.**

## Zakres
Strategie, kontekst rynkowy, CrewAI synteza i krytyka, walidacja Python, rekomendacje wersjonowane, Shadow od pierwszego kwalifikującego się sygnału.

## Definition of Done
Sygnał→Kafka→analiza→zwalidowana rekomendacja z wejściem/SL/TP lub WAIT/AVOID; REST pokazuje wersję, dowody i wynik walidacji.

Każdy etap: uruchomienie z Docker Compose, migracje, test integracyjny REST, test ścieżki Kafka gdy dotyczy, logi i trace, test ręczny UI, dokumentacja konfiguracji.

## Poza zakresem
Funkcjonalności późniejszych etapów. Brak backtestingu, CFD, automatycznej realizacji rzeczywistych zleceń.
