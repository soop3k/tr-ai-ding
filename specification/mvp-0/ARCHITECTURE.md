# Architektura
## Diagram
```mermaid
flowchart TD
  subgraph Browser[User browser]
    B[React runtime - REST client]
  end
  B -->|HTTPS static asset requests| N[Nginx Basic Auth]
  N -->|Static asset routing| F[Frontend static HTML JS CSS]
  B -->|Initiates HTTPS REST requests| N
  N -->|Forwards API requests| A[Django DRF]
  A -->|Unit of Work| P[(PostgreSQL)]
  O[Outbox publisher] -->|read and confirm| P
  O --> K[Kafka KRaft]
  K --> W[FastStream system worker AsyncIO]
  W --> Flow[CrewAI Flow - Python-only]
  Flow -->|Diagnostic Python step| P
  W -->|Unit of Work / Inbox / Jobs| P
  M[Technical maintenance loop] --> P
  A -. OTLP .-> T[OTel Collector]
  O -. OTLP .-> T
  W -. OTLP .-> T
  T --> J[Jaeger]
  T --> L[Loki]
  R[Prometheus] --> T
  G[Grafana] --> R
  G --> L
  U[Kafbat UI] --> K
  N --> G
  N --> J
  N --> U
```

React działa w przeglądarce i inicjuje żądania REST. Nginx wyłącznie przekazuje żądania oraz obsługuje routing, TLS i Basic Auth; statyczny frontend nie wykonuje wywołań biznesowych. Zobacz [diagram sekwencji](../ARCHITECTURE.md#browser-communication-sequence). Docelowo każde zadanie aplikacyjne, w tym jednoetapowa diagnostyka techniczna, przechodzi przez CrewAI Flow bez wywołania LLM. Wprowadzamy CrewAI Flow już w 0A; pełną historię kroków i recovery uzupełniamy w 0B. Obowiązuje POC04 i [plan przyrostów](IMPLEMENTATION_PLAN.md).

## Procesy i odpowiedzialności
| Compose service | Odpowiedzialność | Dostęp |
|---|---|---|
| nginx | TLS, Basic Auth, routing, same origin | 80/443 host |
| frontend | Statyczny build React/Vite; bez serwerowej logiki biznesowej | internal |
| backend | Migracje na starcie, DRF, health, job use cases | internal |
| worker-system | FastStream, CrewAI Flow, handler testowy, heartbeat, retry | internal |
| outbox-publisher | Adapter biblioteki, publish/ack | internal |
| postgres | Jedna baza public; migracje | internal |
| kafka | Single broker KRaft, trwały storage | internal |
| otel-collector | OTLP, eksport telemetry | internal |
| jaeger | Trace storage z retencją 7 dni | proxy only |
| prometheus | Metryki 7 dni | internal |
| loki | Logi 7 dni | internal |
| grafana | Dashboardy, logi | proxy only |
| kafbat-ui | Podgląd broker/topic/lag | proxy only |

P: techniczne maintenance (lease reaper oraz uruchamianie zadania retention przez Python-only Flow) jako pętla w osobnym procesie z tego samego obrazu lub w dedykowanym zadaniu procesu systemowego z pojedynczym właścicielem; preferowany osobny service `maintenance`, nie APScheduler. Konkretny mechanizm i zasoby sprawdzić w PoC. Nie uruchamiać cleanup w każdym web workerze. Dodatkowy agent zbierający logi kontenerów tylko jeśli collector nie obsłuży wybranej ścieżki; nie zakładać natywnej funkcji bez weryfikacji.

## Repozytorium
```text
backend/
  config/{settings,urls,asgi,composition}.py
  modules/jobs/{domain,application,infrastructure,presentation,contracts,migrations,tests}/
  modules/system/{domain,application,infrastructure,presentation,contracts,tests}/
  shared/{messaging,persistence,observability,configuration,exceptions,api}/
  tests/{integration,bdd,contracts,architecture}/
  requirements/{base.in,base.txt,dev.in,dev.txt}
  manage.py
  pyproject.toml
  Dockerfile
frontend/src/{app,features/system,shared,generated}/
frontend/{tests,package.json,package-lock.json,Dockerfile}
config/{application,messaging,workers,observability}.yaml
infrastructure/{nginx,kafka,observability}/
specification/mvp-0/
openspec/
scripts/
compose.yml
.env.example
Taskfile.yml
tasks/
AGENTS.md
README.md
```
## Granice
Domain = encje, value objects, invariants, pure Python. Application = use cases i porty (repository, unit of work, message publisher, clock, job service). Infrastructure implementuje porty przez Django ORM/FastStream/bibliotekę Outbox. Presentation mapuje HTTP. Contracts = publiczne DTO/Protocol, Pydantic dla komunikatów. Manual DI w composition root per entrypoint. Żadna domena nie importuje ORM innej domeny; jobs dostępny przez publiczny port. Django discovery: moduł `models.py` importuje modele persistence, AppConfig oraz migracje w standardowej lokalizacji. `shared` nie importuje domen. Test importów egzekwuje reguły. Mixiny opcjonalne; nie udają append-only enforcement, które zapewnia logika i testy.

## Transakcje i AsyncIO
UoW adapter używa transaction.atomic; publish oznacza zapis Outbox, nie sieciowy publish. Całą synchroniczną sekcję ORM wykonujemy przez bezpieczny most sync-to-async; nie przenosimy połączeń między wątkami. Nie trzymać transakcji podczas await/LLM/sieci. CPU-bound poza event loop. Worker per domena ze wspólnego obrazu; w MVP-0 wyłącznie system worker. Kontrola współbieżności i commit offsetów musi respektować luki w partycji; w PoC preferować jedną aktywną wiadomość na partycję, równolegle między partycjami. Nie potwierdzać offsetu n+1 przed trwałym rozstrzygnięciem n.

## Build and test architecture
Obowiązuje [BUILD_AND_TEST.md](BUILD_AND_TEST.md): multi-stage Python i React, wspólny runtime backendu, osobne obrazy check, jeden Compose i profil checks. Wszystkie artefakty procesu w repozytorium.
