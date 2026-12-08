# PoC — minimalne potwierdzenie technologii

PoC potwierdza, że technologia realizuje wymagany przypadek użycia. Najmniejszy działający komponent należy do kodu runtime, nie tests. Dowodem może być istniejący adekwatny test lub rzeczywiste uruchomienie na autoryzowanym stosie developerskim z izolowanymi danymi. Nie wymagamy osobnego harnessu, kontenera ani testu integracyjnego tylko dlatego, że istnieje ID PoC. Nie duplikować testów produktu.

| ID | Technologia | Minimalny dowód |
|---|---|---|
| POC01 | Zatwierdzony mechanizm Outbox + Django PostgreSQL | Job i Outbox zapisane w jednej transakcji, wspólny rollback, rzeczywista publikacja Kafka. |
| POC02 | FastStream + AsyncIO + Django | Rzeczywista wiadomość Kafka, zapis w DB, ACK po commit, Inbox i deduplikacja powtórzenia. |
| POC03 | OpenTelemetry | Wspólny z T14 rzeczywisty job i trace REST→Outbox→Kafka→worker→Flow w Jaeger; w 0B świeży powiązany log Loki, odczyt metryk i dostęp do Grafana/Kafbat; trwały storage i konfiguracja retencji wg T23. |
| POC04 | CrewAI Flow + FastStream + Django | Rzeczywisty Python-only Flow wykonuje krok i zapisuje wynik przez UoW bez LLM/klucza modelu; powiązanie kroku z jobem. |

Scenariusze crash/restart, offset/rebalance, retry/recovery, lease/fencing, durable step history, timeout, nieblokujący handler i brak podwójnego efektu pozostają wymaganiami produktu i zwykłych testów oraz kryteriów odbioru. Nie powtarzać ich w oddzielnej baterii PoC. POC03/T14 to jeden smoke, T23 kontrola konfiguracji i storage; bez dodatkowych testów observability.

Zapis w istniejącym progress: wynik, polecenie lub referencja do aktualnego dowodu, istotne ograniczenie i następny krok. Nie tworzyć osobnych raportów ani macierzy dowodowych. Brak dowodu = BLOCKED, nie PASS; wykazany błąd technologii = FAIL. W przypadku niesprawnego starego fixture sprawdzić wymagany przypadek na aktualnym stosie; nie naprawiać zbędnego fixture. Zwykła przebudowa nieaktualnego obrazu aplikacji i uruchomienie brakujących usług w autoryzowanym środowisku jest dozwolone przy zachowaniu danych.

PoC realizujemy przyrostowo. Minimalna zdolność wymagana przed pracą, która rzeczywiście od niej zależy. B1 nie jest globalną bramką całej implementacji 0B; brak POC03 nie blokuje niezależnej logiki jobs/REST/UI. Zachować jedną jawną akceptację zakresu i planu, odbiór 0A/AFR, wymagane review i pełny odbiór 0B, w tym aktualne POC01–04 oraz obowiązkową regresję. Nie opierać implementacji na niezweryfikowanej niezbędnej własności bezpieczeństwa, transakcyjności lub niezawodności.

Pierwotny wybór python-outbox-core obowiązuje, o ile nie został zastąpiony jawną decyzją użytkownika zapisaną w execution/approvals. W takim przypadku uzgodnić pozostałe kontrakty/specyfikację bez ponownego PoC samej nazwy biblioteki. Nie zmieniać technologii bez zgody. Zachować lockfiles i natywne narzędzia; nie blokować pracy na formalnym raporcie wersji.
