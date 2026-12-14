# Proposal

## Why

MVP-1A–1D can import market data and produce validated technical and AI reports, and the live-model path has been accepted. MVP-1E completes the operator view and proves those workflows remain reliable under saturation and message redelivery.

## What Changes

- Complete the Polish UI-16: active work, filtered history, an accessible step graph and attempt detail, trace navigation, KPI and usage trends, and validated per-run overrides.
- Separate market-data and analysis worker services without replacing the Job Registry, CrewAI Flows, outbox, or diagnostic worker behavior. Enforce separate bounded worker limits and a shared provider limit across services.
- Preserve existing job retry, recovery and cancellation behavior while verifying compatible delivery and duplicate handling through real PostgreSQL and Kafka.
- Worker/job recovery enhancements, retention changes and Kafka dead-letter handling are deferred. Existing policies, stored evidence and audit protections remain unchanged.
- Run the final MVP-1 regression and demonstrate the monitored paths for acceptance. No news, recommendations, trading, scheduling, new external services, or MVP-2 terminal. No paid calls or deployment are authorized by this proposal.

## Capabilities

### New Capabilities

- `execution-monitoring`: Real job, step, history, usage and statistics views and bounded per-run controls within the existing REST namespace and UI-16.
- `worker-reliability`: Independent execution lanes, shared provider limits, and preserved job semantics.

### Modified Capabilities

None. The canonical diagnostic-job contract and accepted MVP-1A–1D workflows remain compatible.

## Impact

Affects the existing Job Registry, FastStream worker and publisher wiring, market-data provider path, LLM usage reads, UI-16, canonical OpenAPI and generated client, Compose services, and isolated verification. No framework replacement or host security change. The previously documented Promtail isolation failure remains an explicit limitation, not a passing regression.
