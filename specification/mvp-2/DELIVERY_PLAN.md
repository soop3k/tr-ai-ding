# Plan dostawy MVP-2
Zatwierdzony podział A–D, szczegóły techniczne w OpenSpec. Przed implementacją odbiór wizualny pięciu makiet. Używać aktualnego AGENTS.md i istniejących skilli, native Codex bezpośrednio, OMX opcjonalny; subagent tylko gdy uzasadniona korzyść. Bez obowiązkowego restartu sesji, dodatkowych bramek, powtarzania ważnej weryfikacji bez zmian. Monitorować rzeczywiste zużycie kredytów/tokenów i wynik funkcjonalny per przyrost; 2A baseline; brak sztywnego limitu 100 kredytów. Nie mylić kosztu developmentu z budżetem LLM aplikacji.

| Przyrost | Zakres | Odbiór |
|---|---|---|
| 2A | Katalog, watchlista, lokalne read-side, rejestracja i paginacja | Rzeczywisty instrument, trwałość, brak duplikatów, usunięcie tylko wpisu, brak automatycznych jobów, pomiar watchlisty |
| 2B | Terminal, dwa wykresy, paginacja, wskaźniki, warstwy, synchronizacja, snapshot read-side | Wykresy z bazy, stabilne wartości i granice stron, poprawna rozgrzewka, snapshot, stale/empty, pomiar |
| 2C | Konfiguracja i wyniki, presety, ręczne import/technika/AI, historia, monitoring | Przyrostowy import, oba interwały, AI tylko na żądanie i reuse, budżet, niezmienność, historia i linki |
| 2D | Dashboard i ustawienia, integracja, odbiór | Pulpit z realnymi agregatami, trwałe preferencje, pięć ekranów zgodnych z makietami, regresja MVP-1 i końcowy pomiar |

Zależność 2B od istniejącego importu i snapshotów; 2C uzupełnia wygodny UX, nie przebudowuje silnika. Każdy przyrost spójny i możliwy do odbioru, bez osobnych sztucznych bramek.

## Kryteria przekrojowe
- REST integracja i kontrakt + wygenerowany TS, Django migracje i testy domenowe, React komponenty i Playwright, Kafka tylko gdy dotyczy. Zachować istniejące wymagania coverage, lint/types/format, audyt i guard. Testy izolowane sekwencyjnie; jedna instancja aplikacji i zachowanie Guacamole/bazy.
- Przypadki: nieobsługiwany instrument/feed, nieaktualne dane, pusta baza, brak historii rozgrzewki, 429/503, brak LLM, błędna konfiguracja, duplicate mutation, zmiana interwału w trakcie odczytu, historia wygasła, dwa instrumenty o tym samym tickerze, niezgodne feedy. Brak mocków jako końcowego dowodu realnej integracji. Reuse ważnych dowodów MVP-1, nie powtarzać płatnych wywołań bez potrzeby.
- Performance na VPS: watchlista <1 s, terminal z zapisaną historią <2 s, zmiana interwału z danymi <1 s, przełączenie załadowanej warstwy <100 ms; 500 świec na wykres początkowo; zero automatycznych wywołań LLM. Udokumentować dataset, liczbę instrumentów, stan cache, sprzęt i sposób pomiaru; cele do weryfikacji, nie deklarować pass bez dowodu.
- Brak regresji UI-00/UI-16/UI-19, dotychczasowych REST/Kafka, budżetu, retry/cancel, provenance i niezmienności snapshotów.
- Odbiór funkcjonalny i końcowy zgodnie z AGENTS.md. Jeden branch mvp-2 z aktualnego main; końcowy PR automatycznie po akceptacji, bez automatycznego merge/deploy. W tym commicie wyłącznie dokumentacja.
