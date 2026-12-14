# UI-01 — Pulpit główny /dashboard
Cel: centrum operacyjne dostępnych instrumentów i analiz, nie portfel.
Układ 12 kolumn: cztery KPI (obserwowane, analizy dziś, nieaktualne dane, koszt AI dziś), tabela obserwowanych ~8 kolumn siatki, ostatnie analizy ~4, aktywne zadania i błędy. Cena ostatniej zapisanej świecy z walutą, czasem i feedem; zmiana z jawną podstawą, RSI/RVOL z interwałem. Ostatnie analizy: instrument, typ, interwał, czas, status i rzeczywisty wynik opisowy tylko gdy dostępny. Link do terminala/snapshotu, UI-16 dla joba, UI-04 dla watchlisty. Odśwież odczytuje bazę, nie importuje ani nie analizuje. Nowa analiza otwiera UI-08. KPI z rzeczywistych danych; brak danych/nieznany koszt jawny. Bez portfolio, kapitału, rekomendacji, kalendarza i alertów inwestycyjnych.
Odbiór: dane po zmianach watchlisty i jobów, prawidłowe stany puste/błędu, brak wywołań dostawców/LLM przy odczycie.

## Wspólne wymagania
Zob. ../../UI_DESIGN.md i ../../DECISIONS.md. Rzeczywiste REST, stany loading/empty/error/stale, brak fikcyjnych wartości, dostępność klawiaturą. Zachować nawigację, kontekst i istniejące ekrany MVP-1. Nie aktywować funkcji przyszłych etapów.
