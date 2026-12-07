# Kafka — kontrakty Commands / Events (P)
Topiki `system.commands`, `system.events`; consumer group `traiding.system.diagnostics.v1`. Event consumer testowy może używać oddzielnej grupy; nie implementujemy niepotrzebnych konsumentów biznesowych. Jedna instancja KRaft, 3 partycje commands i events proponowane dla PoC, replication factor 1 (brak HA), acks=all, auto topic creation off, init idempotent. Klucz Kafka = job_id (porządek dla jednego job w danym topic). JSON + Pydantic strict validation; schema_version=1. Nie mylić correlation_id z trace_id. Headers UTF-8 traceparent, tracestate opcjonalnie; payload nie zawiera sekretów ani pełnych stack trace.

## Envelope
```json
{"message_id":"d1b51ab4-7a3d-4c54-a100-000000000001","message_type":"RunSystemDiagnostic","message_kind":"COMMAND","schema_version":1,"correlation_id":"d1b51ab4-7a3d-4c54-a100-000000000002","causation_id":null,"timestamp":"2026-12-03T19:00:00Z","source":"system","payload":{"job_id":"d1b51ab4-7a3d-4c54-a100-000000000003","generation":1,"attempt_in_generation":1,"mode":"SUCCESS"}}
```
[JSON Schema](contracts/message.schema.json) normatywna dla MVP-0. Pydantic discriminated union po message_type; extra forbid; UUID, timezone-aware timestamp. Zmiana łamiąca kompatybilność wymaga nowej wersji, testów i decyzji. Nie wprowadzamy Schema Registry.

| Type | Kind | Topic | Producer | Consumer | Payload |
|---|---|---|---|---|---|
| RunSystemDiagnostic | COMMAND | system.commands | API / worker retry | worker-system | job_id, generation, attempt_in_generation, mode |
| SystemDiagnosticCompleted | EVENT | system.events | worker-system | diagnostyka/ przyszłe | job_id,generation,execution_id,result |
| SystemDiagnosticFailed | EVENT | system.events | worker-system | diagnostyka/ przyszłe | job_id,generation,execution_id,error_code |
| SystemDiagnosticInterrupted | EVENT | system.events | maintenance | diagnostyka/ przyszłe | job_id,generation,execution_id,error_code |

Retry techniczny: nowy command message_id, ten sam correlation_id/job/generation, causation_id=poprzedni message_id, increment attempt_in_generation. Niewysłany Outbox może zostać ponownie wybrany w ograniczonej kolejnej próbie; MVP-0 nie wymaga delayed retry, pola `available_at` ani osobnego retry topic/DLQ. Nie dodawać własnego systemu kolejkowego bez zgody. Ręczne retry nowa generacja. Event terminalny zawiera causation_id polecenia, które doprowadziło do efektu; interrupted używa aktywnego command. Job+Inbox+event atomowo. Unknown schema/invalid JSON: sanitized log z topic/partition/offset, counter, commit po trwałym rozstrzygnięciu; jeżeli da się bezpiecznie skorelować z istniejącym jobem, oznaczyć FAILED przez use case; nie ufać dowolnemu job_id z uszkodzonej wiadomości. Brak DLQ zatwierdzony: niepoprawne komunikaty nie są odzyskiwalne z aplikacji po retencji Kafka. Outbox publish awaria odrębna od handler retry: nie kasować niewysłanego komunikatu; retry z ograniczonym tempem i alarmem.

## Offset i deduplikacja
Ack dopiero po commit DB lub trwałym zapisie kolejnej próby. Nie stosować auto-ack przed efektem. W razie transient DB outage nie commitować; pause/backoff albo restart. Duplikat message_id+consumer_name -> no-op i ack. Claim RUNNING sprawdzany atomowo wraz z generacją/active_message_id. Jeżeli duplicate podczas aktywnej próby, nie uruchamiać ponownie i nie commitować wcześniejszego nierozstrzygniętego offsetu. Stary/terminalny/nieistniejący job -> no-op. Kafka rebalance i shutdown wymagają testu. Exactly-once tylko jako idempotentny efekt w DB, nie gwarancja pojedynczego dostarczenia.
