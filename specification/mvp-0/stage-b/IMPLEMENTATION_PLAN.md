# Plan 0B

| ID | Pozostały zakres | Zależności |
|---|---|---|
| B0 | Weryfikacja odbioru 0A i akceptacji Agent Framework Review, aktualizacja DAG | AFR |
| B1 | Pozostałe PoC01–04 przed zależnym kodem | B0 |
| B2 | P3/P4: pełne jobs, retry/recovery, monitoring kroków, maintenance/retencja | B1 |
| B3 | P5: pełne kontrakty REST, CSRF, Swagger i TS | B2 |
| B4 | P6: AppShell, pełny UI-00 i placeholder | B3 |
| B5 | P7: pełne telemetry, retencja, proxy i zabezpieczone subdomeny | B1/B3 |
| B6 | P8: pełna regresja, QG-3, pomiary, runbook, autoryzowany odbiór | B2–B5 |

Nie powtarzaj ukończonego zakresu P0–P7; potwierdź stan w kodzie i dowodach. Każdy przyrost wymaga G1/G2 wg polityki Lean (łączna akceptacja w FAST/STANDARD, osobna w STRICT) oraz QG-1/QG-2. Pełne PoC muszą przejść przed odbiorem. B4/B5 mogą być niezależne po kontraktach.
