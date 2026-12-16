# Backend MVP-3 — szkic do uzgodnienia

## Odpowiedzialność
Python scheduler, nocny import, pięciominutowy cykl, deterministyczne pluginy, selekcja z akceptacją.

## Dane / proponowane encje (niezatwierdzone migracje)
Schedule, ScheduledRun, TechnicalSignal, ScanRun, ScanCandidate, PluginConfiguration.

## REST (kandydaci, prefix /api/v1)
POST /scans; GET /scans/latest; POST /scan-candidates/:id/approve; POST /scan-candidates/:id/reject; GET /jobs.

## Kafka (kandydaci)
scan.requested.v1; scan.completed.v1; technical.signal.detected.v1.

## Pytania przed zamknięciem
- Dokładny zakres wejść/wyjść, właściciel danych i reguły walidacji?
- Schemat tabel, klucze, indeksy, retencja i migracje?
- Kontrakty REST, zdarzenia Kafka, klucz partycji, retry, DLQ i idempotencja?
- Co liczy Python, co interpretuje CrewAI, jak testujemy błędy?
- Kryteria odbioru, trace, koszty, bezpieczeństwo i zależności?

Nie implementować na podstawie tego szkicu bez zatwierdzenia szczegółów etapu.

## Pattern Detection Engine — rozszerzenie zakresu
Zob. [PATTERN_DETECTION.md](PATTERN_DETECTION.md). Wspólny rejestr deterministycznych pluginów, nie osobny serwis/worker. Detektory korzystają z zamkniętych świec i istniejących wskaźników, zgodnej tożsamości serii oraz wersjonowanej konfiguracji. Wykryte zdarzenia i zmiany stanu zachowują dowody i czas faktycznej dostępności. Rozważyć wykorzystanie TechnicalSignal i PluginConfiguration zamiast duplikowania encji. Skaner i cykl korzystają z tego samego wyniku; deduplikacja powtórnych cykli. REST odczytu formacji i historii oraz konfiguracji, ręczne uruchomienie przez istniejący mechanizm jobów; dokładne payloady i ewentualne zdarzenia Kafka do uzgodnienia. Nie tworzyć osobnego procesu LLM na każdą formację. Późniejsze strategie konsumują wersjonowane sygnały, nie fikcyjne rekomendacje.
