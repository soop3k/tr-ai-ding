# Bramki PoC
PoC w docelowym repo jako testy integracyjne, przed zależną implementacją. Każdy raport: wersje lockfile, środowisko, polecenia, wynik PASS/FAIL, dowody log/trace, ograniczenia i rekomendacja. Nie zmieniaj zatwierdzonej architektury bez zgody użytkownika.

| ID | Weryfikacja | PASS |
|---|---|---|
| POC01 | python-outbox-core + Django PostgreSQL | ten sam transaction.atomic obejmuje job i wpis biblioteki; rollback obu; Kafka ack przed mark published; crash przed/po ack i restart; headers/key zachowane; niewysłany Outbox możliwy do ponownej publikacji bez delayed retry |
| POC02 | FastStream + AsyncIO + Django | 3 równoległe partycje, brak blokowania loop; bezpieczne transakcje; Inbox atomic; ack po commit; duplicate/rebalance/restart; timeout/retry i manual recovery bez stale writes |
| POC03 | OpenTelemetry | kontekst REST zapisany w Outbox, propagation Kafka, consumer span i DB; powiązanie w Jaeger; logi Loki po trace ID; awaria telemetry nie psuje job; trwały trace storage z retencją 7 dni |
| POC04 | CrewAI Flow + FastStream + Django | 0A: jednoetapowy Python-only Flow, zero wywołań LLM, kontrolowany timeout i błąd, nieblokujący handler, wynik przez UoW, trace i dowód wykonania kroku. 0B: recovery, retry, lease/fencing, trwała historia kroków i brak podwójnego efektu DB; brak samoczynnego wznowienia starej próby. |

POC01–04 można wykonać przyrostowo wg planów 0A/0B. Przed zależną implementacją wymagana pozytywna weryfikacja odpowiedniej części; pełne PASS wszystkich PoC wymagane do odbioru 0B. Minimalna korelacja w Jaeger jest częścią 0A, Loki/retencja i pozostałe wymagania POC03 częścią 0B. Nie przenosić obowiązkowej weryfikacji bezpieczeństwa transakcji/ack/dedup poza przyrost, który z nich korzysta.

Nie zakładać, że biblioteki mają odpowiednie API. W szczególności sprawdzić, czy python-outbox-core dostarcza wystarczająco gotowy publisher i storage contract, a nie tylko abstrakcję. Adaptery do portów są dozwolone; zastępowanie całego mechanizmu nie. Jeżeli FAIL: zatrzymać zależny pakiet prac, przedstawić użytkownikowi przyczynę, dowody, możliwe alternatywy, zakres własnego kodu i wpływ na zasoby. Bez Celery/Redis/Debezium/DLQ ani zamiany FastStream bez zgody. Wersje utrwalić dopiero po PASS; raport nie jest dowodem wykonania w tej specyfikacji.
