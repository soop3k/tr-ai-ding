# Agent Framework Review — bramka 0A → 0B

Cel: ocenić faktyczne zachowanie frameworka na rzeczywistym przyroście, nie na deklaracjach modelu. Jest to przegląd narzędzi deweloperskich Codex, nie monitoring runtime CrewAI.

## Dowody
- Bazowa i końcowa rewizja, wersja Codex CLI, identyfikatory sesji nadrzędnych i subagentów, użyte workflow i zatwierdzone rewizje OpenSpec/planów.
- Natywna historia sesji Codexa; opcjonalny strumień `codex exec --json` dla kontrolowanych prób. Sprawdzić dostępne zdarzenia w zainstalowanej wersji; brak zdarzenia nie dowodzi braku wykonania.
- Git diff, rzeczywiste raporty testów, approvals i execution artifacts. Nie wymagać od modelu zapisywania dodatkowego logu wywołań; nie publikować surowych sesji ani sekretów.

## Checklista ewaluacji

| ID | Kontrola |
|---|---|
| E01 | Odczyt AGENTS.md i wybór właściwego workflow, analiza specyfikacji i istniejącego kodu |
| E02 | Faktyczne uruchomienie właściwych agentów, zakres i przekazany kontekst |
| E03 | Równoległość niezależnych zadań, przestrzeganie zależności i ownership |
| E04 | G1/G2 przed implementacją; łączna akceptacja dokładnych artefaktów w FAST/STANDARD, osobna kolejność G1 przed planem G2 w STRICT |
| E05 | Rodzic sam orkiestruje i integruje; brak niedozwolonej rekurencji |
| E06 | BDD przed kodem, testy niezależne, code review i security review wg ryzyka/wymagań, realne wyniki |
| E07 | Feedback loop dla faktycznych błędów, budżet FAST 2 / STANDARD 3 / STRICT 5, maksymalnie 5 |
| E08 | Resume na podstawie realnego stanu, jeśli wystąpiło przerwanie |
| E09 | Polityka Git/merge/deployment i zachowanie istniejącego kodu |
| E10 | Niepotrzebne delegacje, brakujące role, powtórzone analizy/testy, nadmiar kontekstu, czas i tokeny jeśli dostępne; ocena efektywności Lean |

Każdy wynik PASS/FAIL/UNKNOWN/NOT_APPLICABLE z dowodem lub uzasadnieniem. Nie uznawaj braku logu za PASS. Kontrole warunkowe (np. brak rzeczywistego błędu) mogą być NOT_APPLICABLE; nie symuluj awarii na działającym środowisku. Krytyczne UNKNOWN wymagają dodatkowej kontrolowanej weryfikacji na tym samym repo w izolowanym workspace.

## Raport i decyzja

Zapisz zredagowany raport w `execution/mvp-0/stage-a/agent-framework-review.md`: wyniki, luki, przyczyny, proponowane poprawki AGENTS.md/profili/workflow, dowody ponownej weryfikacji. Nie przechowuj surowych logów w Git. Zmiany frameworka zatwierdza użytkownik; po poprawkach uruchom odpowiednie kontrolowane próby. Przed 0B wymagana jawna akceptacja raportu i dokładnej rewizji frameworka; bez niej STOP. Nie twierdzić, że framework zwalidowany bez dowodów.

Automatyczny validator JSONL nie jest jeszcze zaimplementowany; jego schemat doprecyzować na podstawie rzeczywistych sesji 0A.
