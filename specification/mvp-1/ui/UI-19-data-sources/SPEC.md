# UI-19 — Źródła danych
KPI dostępne, opóźnione, nieskonfigurowane. Tabela źródło, rodzaj, rola primary/fallback/additional, status, czas danych, aktywność. Typy OHLCV, makro, wiadomości, FX, ratingi; opcjonalny status LLM i pgvector. Szczegóły konsekwencji dla decyzji; test połączenia, konfiguracja dostawcy, klucz API maskowany, historyczne nocne pobieranie i intraday, zapasowy dostawca. Ostrzeżenie przed wyłączeniem krytycznego źródła; przy braku notowań blokuj nowe Paper wejścia, nie fikcyjne ceny. Nie pokazuj tajnych kluczy w logach. Dostawcy i ceny/licencje do wyboru przed implementacją.

**Pierwszy etap: MVP-1.** Docelowy UX zatwierdzony; szczegóły implementacji i kontrakty do zatwierdzenia w etapie.

## Układ, dane i funkcje


## Akcje i nawigacja
| Akcja / kontrolka | Interfejs (propozycja) | Zachowanie |
|---|---|---|
| Test połączenia | POST /sources/:id/test | Zadanie i wynik bez ujawniania sekretów |
| Konfiguruj | LOCAL | Otwórz formularz |
| Zapisz | PATCH /sources/:id | Walidacja konfiguracji |
| Włącz/wyłącz | PATCH /sources/:id | Potwierdź krytyczne źródło |
| Import ręczny | POST /imports | Zadanie 202 |
| Szczegóły | GET /sources/:id | Aktualność i konsekwencje |

NAV = nawigacja React; LOCAL = stan widoku; LINK = źródło zewnętrzne; pozostałe = REST /api/v1. Filtry, sortowanie, zakładki, okresy i warstwy wykresów nie zmieniają danych domenowych. Zmiany filtrów nie wywołują analiz.

## Stany i reguły akcji
- Loading, empty, error, stale i brak uprawnień; nie pokazuj fikcyjnego sukcesu.
- Akcje mutujące: walidacja, pending, blokada ponownego kliknięcia, potwierdzenie gdy destrukcyjne, błąd z możliwością retry, odświeżenie przez REST po sukcesie. Zadanie asynchroniczne: 202 + jobId, polling REST, status terminalny; nie oznaczaj jako wykonane przed wynikiem.
- Akcje zależne od późniejszego etapu są niewidoczne albo wyłączone z opisem. Wspólne reguły w UI_COMMON.md.

## Rozbudowa przyrostowa
MVP-3 nocne importy; MVP-5 dodatkowe typy i fallback; MVP-6 status pamięci.

## Odbiór
Każda powyższa akcja ma test happy path, błąd i stan niedostępności (jeśli dotyczy); nawigacja zachowuje kontekst; dane pochodzą z REST, nie z mocków na końcu etapu. Placeholder UI-14 nie wymaga API.

## Do doprecyzowania w warsztacie etapu
Dokładne payloady, walidacje pól, komunikaty i makiety stanów; nie są jeszcze zatwierdzonym kontraktem.
