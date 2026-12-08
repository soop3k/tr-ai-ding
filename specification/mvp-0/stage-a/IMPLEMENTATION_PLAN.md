# Plan 0A — działająca aplikacja od pierwszego przyrostu

Restart implementacji: nie odtwarzać poprzedniego scaffold/validatorów. Zachować zatwierdzone technologie, kontrakty, kryteria odbioru i wymagane PoC. P0–P8 pozostają identyfikatorami obszarów; poniższa kolejność dotyczy przyrostów 0A.

| ID | Zakres | Zależności | Obserwowalny wynik |
|---|---|---|---|
| A0 | Minimalny React/Vite AppShell, Django/DRF health, Compose/proxy, niezbędne lockfiles i Taskfile | — | Uruchomiona strona odczytuje rzeczywisty health z Django przez proxy |
| A1 | PostgreSQL, migracje/readiness, Kafka, minimalna konfiguracja usług | A0 | Działający stos z DB i brokerem; UI nadal działa |
| A2 | Przyrostowe POC01–04 w modułach runtime, z izolowanymi testami rzeczywistych granic | A1 | Dowody atomicity, dedup, ack, Flow i trace; kod wielokrotnego użytku w backend |
| A3 | Minimalne jobs, outbox/inbox, worker i Flow; użyć zweryfikowanych komponentów A2 | A2 | Trwały wynik, podstawowy retry/timeout i bezpieczeństwo prób |
| A4 | Create/status/result REST i kontrakty | A3 | Rzeczywiste endpointy |
| A5 | React diagnostic UI, rzeczywiste akcje i polling | A4 | Użytkownik tworzy job i widzi wynik |
| A6 | Podstawowa korelacja OTel/Jaeger | A2–A4 | Trace end-to-end |
| A7 | Regresja 0A, dowody i odbiór | A3–A6 | Wszystkie kryteria 0A |
| AFR | Agent Framework Review | A7 | Jawna akceptacja przed 0B |

A0: utworzyć rzeczywisty kod React i Django w pierwszym pakiecie. Nie kończyć go na katalogach, konfiguracji lub testach struktury. Native package managers generują i instalują lockfiles; standardowe build/health/checks potwierdzają działanie. Nie pisać własnych parserów hashy, walidatorów zależności ani testów samych narzędzi. Wymagane kontrole wykonywać w odpowiednim zakresie, nie powtarzać poprawnych wyników bez zmiany wejść.

A2: każda niezbędna część PoC musi przejść przed zależną implementacją; minimalny rzeczywisty komponent będący przedmiotem PoC powstaje w docelowym module aplikacyjnym. Testy importują go lub uruchamiają przez realny interfejs. Wyłącznie izolowane eksperymenty nieprzeznaczone do reuse mogą pozostać w harnessie, nie jako dowód funkcjonalności. Po PASS użyć komponentu w A3/A6 zamiast pisać go drugi raz. A5/A6 mogą być równoległe po ustabilizowaniu kontraktów.

Każda zmiana ma OpenSpec i plan, jedna akceptacja zakresu i planu, niezależne testy/review i odbiór funkcjonalności. Zakres obowiązkowych kryteriów, coverage i security bez zmian. Zapisz identyfikator sesji Codexa i bazową rewizję; nie twórz dodatkowego logowania. Jeden branch implementacyjny dla całego MVP, bez automatycznych branchy per PoC/feature; parent kontroluje Git i zatwierdzone merge.
