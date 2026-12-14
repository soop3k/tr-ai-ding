# Design

## Context

The merged MVP-1A–1D base provides a shared jobs worker, PostgreSQL registry/outbox/inbox, native Flows, frozen technical/AI evidence, reservation accounting, and basic UI-16 status and usage. This change extends those owners rather than replaying accepted implementation. PR #41 landed at `1ba964a`; the existing real Alpaca and model smoke records remain evidence for unchanged paths, not a deployment claim.

## Goals / Non-Goals

**Goals:** Complete the operator view, verify lane isolation and shared provider limits, and keep deployed contracts additive.

**Non-Goals:** A new execution engine, manual pause/resume, Kafka dead-letter handling, global settings writes from UI, new worker/job recovery or retry policies, retention changes, or an observability-stack redesign.

## Decisions

1. **Keep one registry and split delivery by command domain.** Run market-data and analysis workers from the same existing image, with the current diagnostic worker path preserved. Use fixed command lanes by domain, never per-job or per-step topics. The common publisher continues using the stored outbox topic; keep a compatible handler for previously enqueued commands on the legacy topic and route new work only once. Prefer this over competing groups on a shared topic with duplicated processing. Prove lane ownership and backward compatibility before retiring any legacy consumer; do not retire one as part of this proposal.
2. **Coordinate admission in existing PostgreSQL transactions.** Bound lane concurrency and share provider quota/concurrency across import, source test and full analysis. Prefer short transactional admission and expiring fenced slots to process-local semaphores that multiply the provider quota under scaling. Operator settings set positive bounded limits; keep provider-specific defaults conservative and coverage claims within configured entitlement. No database locks held across provider calls. Budget reservations continue through the existing LLM boundary.
3. **Preserve lifecycle and use existing outbox semantics.** Do not redesign job recovery, scheduled cleanup, retry policy, or cancellation. Keep fencing and preserve known and unresolved charges. Keep existing invalid-command handling unchanged; no DLQ topic or handoff is introduced.
4. **Build additive reads from persisted facts.** Add only missing endpoints in the existing jobs namespace; reserve the static statistics path before job IDs. Read graphs from stable Flow step definitions joined to actual attempts and distinguish planned from executed steps. Bound history and statistics windows/paging; aggregate persisted costs without reading raw payloads. UI-16 reuses job links and polling, targets 1s active details / 10s list / 30s statistics, pauses when hidden, backs off on errors and revalidates on focus. Trace URLs come from allowlisted Jaeger configuration; controls use server bounds and freeze run-only choices.
5. **Read audit records as they exist.** Use bounded, typed and sanitized metadata or references. Display expired or unavailable material honestly without changing what is retained, for how long, or how it is cleaned up.

## Risks / Trade-offs

- Changing worker topology can strand queued work or multiply provider capacity. Test compatibility and simultaneous claims on real Kafka/PostgreSQL before preferring new lanes.
- A killed process may leave a charge unknown. Hold its capacity and show uncertainty; never infer non-charge just to unblock a retry.
- The accepted Promtail cross-project isolation observation remains unresolved. Do not present it as a pass or change daemon/security settings or reintroduce the removed test under this plan.

## Migration Plan

Use additive migrations, keep the old consumers/contracts able to handle legacy messages, and provision explicitly versioned Compose services with existing guarded tasks. Keep model routes disabled by default. In the isolated stack, verify migration, legacy delivery and new lane ownership, then run the routing, limits and UI journeys. Roll back new starts/routing by restoring existing worker configuration without deleting provider data, immutable evidence or charges; never drop active queues or persistent volumes. Runtime rollout is separately authorized.
