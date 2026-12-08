# Plan 0B — działające przyrosty

| ID | Pozostały zakres | Zależność implementacji |
|---|---|---|
| B0 | Odbiór 0A i akceptacja AFR | AFR |
| B1 | Minimalne dowody POC01–04; wykorzystać istniejące wyniki i kod | B0 |
| B2 | P3/P4: pełne jobs, retry/recovery, monitoring kroków, maintenance/retencja | B0, wykazana zdolność POC01/02/04 i właściwe niezbędne invariants; nie wymaga POC03 ani zbiorczego B1 PASS |
| B3 | P5: pełne kontrakty REST, CSRF, Swagger i TS | B0, odpowiednie kontrakty i działające elementy B2; niezależne endpointy/kontrakty można rozwijać wcześniej |
| B4 | P6: AppShell, pełny UI-00 i placeholder | B0, uzgodnione kontrakty B3; integracja/odbiór na działającym API |
| B5 | P7: pełne telemetry, retencja, proxy i zabezpieczone subdomeny | B0, istniejący realny job i odpowiednie interfejsy; POC03 można potwierdzić podczas B5 |
| B6 | P8: pełna regresja, końcowy odbiór MVP, pomiary, runbook, autoryzowany odbiór | B1–B5 zakończone i zweryfikowane |

Zależności techniczne dotyczą konkretnych zadań, nie zbiorczego statusu pakietu. Brak review lub dowodu blokuje odbiór danego zakresu, nie niezależną zatwierdzoną implementację. Nie obchodzimy rzeczywistych zależności bezpieczeństwa, niezawodności i kontraktów. Każdy przyrost nadal wymaga jednej akceptacji zakresu i planu oraz odbioru funkcjonalności wg Framework 2.0; brakujące zatwierdzenia przygotować równolegle. B6 i przejście do MVP-1 dopiero po pełnym odbiorze. Na aktualnym branchu zachować działający kod, aktualizować tylko dotknięte OpenSpec/plany i uzyskać wymagane zatwierdzenia zmienionych artefaktów; nie restartować MVP ani powtarzać poprawnych testów.
