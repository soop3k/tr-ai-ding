# Zakres 0A

```mermaid
flowchart TD
    React["React — diagnostic UI"] -->|REST via Nginx| API["Django DRF"]
    API -->|Atomic job and outbox| DB[("PostgreSQL")]
    DB --> Publisher["Outbox publisher"]
    Publisher --> Kafka["Kafka"]
    Kafka --> Worker["FastStream"]
    Worker --> Flow["CrewAI Flow"]
    Flow --> Step["Python SHA-256 step"]
    Step -->|Result via application service| DB
    React -. "REST polling via Nginx" .-> API
    Worker -. "Trace" .-> Jaeger["OpenTelemetry / Jaeger"]
    Flow -. "Step trace" .-> Jaeger
```

| Obszar | W zakresie |
|---|---|
| Runtime | Jeden compose.yml, minimalne usługi, izolowany dostęp testowy; nie wystawiać niezabezpieczonego API |
| Backend | Minimalne moduły jobs/system, Clean Architecture, UoW i DI |
| Persistence | Migracje, minimalny Job Registry, próby, Outbox/Inbox, fencing wymagany dla bezpiecznego retry |
| Messaging | Rzeczywisty Kafka/FastStream, atomowy zapis, dedup i ack po commit |
| Flow | Jeden krok Python SHA-256 bez LLM, minimalny dowód wykonania kroku |
| REST/UI | Create diagnostic, status/wynik przez polling, minimalny health i błędy; prosty ekran bez mocków |
| Reliability | Podstawowy ograniczony retry i timeout; stan trwały, brak podwójnego efektu i stale writes |
| Observability | Korelacja REST/outbox/Kafka/worker/Flow w Jaeger; bez sekretów |
| Quality | Unit, integration, BDD, podstawowy E2E i obowiązujące progi coverage |
| Framework | Zachowanie natywnych dowodów sesji Codexa i przegląd po zakończeniu |

Pełne UI, historia i ręczne recovery w UI, rozbudowane polityki, heartbeat/lease reaper/retencja, pełne dashboardy i docelowy zdalny dostęp są zakresem 0B. Minimalny mechanizm fencing/izolacji konieczny do bezpiecznego wykonania i testów nie może być odłożony. Brak danych giełdowych i LLM.
